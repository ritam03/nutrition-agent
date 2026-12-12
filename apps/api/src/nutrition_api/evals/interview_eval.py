"""Live interview eval (M4 exit check: 10 scripted interviews produce correct profiles).

Each persona's facts are known only to a simulated user (a second, cheaper Gemini model
with its own free quota). The real interview agent talks to it until the user confirms
the summary; the extracted profile is then scored against the persona's expected values.

    uv run interview-eval                 # all personas
    uv run interview-eval --only p03 p04  # some
    uv run interview-eval --out report.json

Needs GEMINI_API_KEY. Free-tier limits are low, so calls are spaced out (--delay).
Transcripts are synthetic, but reports are still kept out of git (write them outside).
"""

import argparse
import json
import sys
import time
from dataclasses import dataclass, field
from datetime import date
from importlib.resources import files
from typing import Any

from pydantic import BaseModel

from ..agents.interview import (
    InterviewState,
    UserFacts,
    greeting,
    is_ready,
    run_turn,
)
from ..llm import LLM, GeminiLLM, LLMBusy, Message
from ..services import get_food_db, today
from ..settings import settings

MAX_TURNS = 30
QTY_TOLERANCE = 0.25


def load_personas() -> list[dict[str, Any]]:
    return json.loads(files(__package__).joinpath("personas.json").read_text("utf-8"))


class SimReply(BaseModel):
    reply: str


SIM_SYSTEM = """You are role-playing a real person chatting with a dietitian app. You are
NOT an assistant. Reply as this person, briefly and naturally (1-3 sentences), answering only
what was just asked. Don't volunteer everything at once.

Your facts: {story}
Your name: {name}. Language: {language}.

Rules: never invent facts that contradict your facts. If asked something your facts don't
cover, give a short plausible answer that fits them. If the dietitian summarises and asks
whether it's right, check it against your facts: confirm if right, otherwise correct it."""

_LANG = {"en": "English", "hi": "as your facts say", "bn": "as your facts say"}


@dataclass
class Check:
    name: str
    ok: bool
    detail: str = ""


@dataclass
class Result:
    persona: str
    turns: int
    checks: list[Check] = field(default_factory=list)
    transcript: list[dict[str, str]] = field(default_factory=list)
    error: str | None = None

    @property
    def passed(self) -> bool:
        return self.error is None and all(c.ok for c in self.checks)


def _paced(llm: LLM, delay: float) -> LLM:
    """Space calls out and wait out short rate limits instead of failing the persona."""

    class Paced:
        def complete(self, system, messages, schema):
            for attempt in range(4):
                time.sleep(delay)
                try:
                    return llm.complete(system, messages, schema)
                except LLMBusy:
                    if attempt == 3:
                        raise
                    time.sleep(30 * (attempt + 1))
            raise AssertionError("unreachable")

    return Paced()


def score(state: InterviewState, expect: dict[str, Any]) -> list[Check]:
    checks: list[Check] = []
    g = state.goal
    if "goal_type" in expect:
        got = g.type.value if g.type else None
        checks.append(Check("goal_type", got == expect["goal_type"], f"got {got}"))
    if "target_kg" in expect:
        ok = g.target_kg is not None and abs(g.target_kg - expect["target_kg"]) <= 0.5
        checks.append(Check("target_kg", ok, f"got {g.target_kg}"))
    if "diet_style" in expect:
        got = state.diet_style.value if state.diet_style else None
        checks.append(Check("diet_style", got == expect["diet_style"], f"got {got}"))
    if "referral" in expect:
        checks.append(Check("referral", sorted(state.referral) == sorted(expect["referral"]),
                            f"got {state.referral}"))
    if "activity" in expect:
        got = state.lifestyle.activity.value if state.lifestyle.activity else None
        checks.append(Check("activity", got in expect["activity"], f"got {got}"))
    for allergy in expect.get("allergies", []):
        ok = any(allergy in a.lower() for a in state.allergies)
        checks.append(Check(f"allergy:{allergy}", ok, f"got {state.allergies}"))
    if expect.get("practical_limits"):
        checks.append(Check("practical_limits", bool(state.practical_limits),
                            f"got {state.practical_limits!r}"))
    for want in expect.get("foods", []):
        found = [i for i in state.items if i.slot.value == want["slot"]
                 and i.food_id in want["food_ids"]]
        name = f"food:{want['slot']}:{want['food_ids'][0]}"
        if not found:
            got = [f"{i.text}->{i.food_id}" for i in state.items if i.slot.value == want["slot"]]
            checks.append(Check(name, False, f"missing; slot has {got}"))
            continue
        if "exact_count" in want and len(found) != want["exact_count"]:
            checks.append(Check(name, False, f"{len(found)} entries (a correction kept both?)"))
            continue
        if "quantity" in want:
            q = found[0].quantity
            ok = q is not None and abs(q - want["quantity"]) <= QTY_TOLERANCE * want["quantity"]
            checks.append(Check(name, ok, f"quantity {q}, want {want['quantity']}"))
        else:
            checks.append(Check(name, True))
    return checks


def run_persona(persona: dict[str, Any], agent: LLM, sim: LLM, on: date) -> Result:
    facts = UserFacts.model_validate(persona["facts"])
    db = get_food_db()
    result = Result(persona["id"], 0)
    state = InterviewState()
    history = [Message("agent", greeting(facts))]
    sim_system = SIM_SYSTEM.format(story=persona["story"], name=facts.name,
                                   language=_LANG[facts.language.value])
    try:
        while result.turns < MAX_TURNS and not state.confirmed:
            if is_ready(state, facts) and state.referral_decision in (
                    "general_guidance_only", "blocked"):
                break  # the agent has explained the referral; nothing more to ask
            # The simulator sees the chat from the other side: agent lines are "user" input.
            flipped = [Message("user" if m.role == "agent" else "agent", m.text)
                       for m in history]
            user_text = sim.complete(sim_system, flipped, SimReply).reply
            turn = run_turn(agent, db, state, facts, history, user_text, on)
            state = turn.state
            history += [Message("user", user_text), Message("agent", turn.reply)]
            result.turns += 1
    except Exception as err:  # report and move on to the next persona
        result.error = f"{type(err).__name__}: {err}"
    result.checks = score(state, persona["expect"])
    if not (state.confirmed or is_ready(state, facts)):
        result.checks.append(Check("completed", False, f"stopped after {result.turns} turns"))
    result.transcript = [{"role": m.role, "text": m.text} for m in history]
    return result


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--only", nargs="*", help="persona id prefixes")
    parser.add_argument("--delay", type=float, default=7.0, help="seconds between calls")
    parser.add_argument("--out", help="write a JSON report (with transcripts) here")
    args = parser.parse_args(argv)
    if not settings.gemini_api_key:
        sys.exit("GEMINI_API_KEY is not set (see .env.example)")
    personas = [p for p in load_personas()
                if not args.only or any(p["id"].startswith(o) for o in args.only)]
    agent = _paced(GeminiLLM(settings.gemini_api_key, settings.gemini_model), args.delay)
    sim = _paced(GeminiLLM(settings.gemini_api_key, settings.gemini_sim_model, 0.7),
                 args.delay)
    results = []
    for p in personas:
        r = run_persona(p, agent, sim, today())
        results.append(r)
        mark = "PASS" if r.passed else "FAIL"
        print(f"{mark} {r.persona} ({r.turns} turns){' ' + r.error if r.error else ''}")
        for c in r.checks:
            if not c.ok:
                print(f"     x {c.name}: {c.detail}")
    passed = sum(r.passed for r in results)
    print(f"\n{passed}/{len(results)} personas passed "
          f"(agent {settings.gemini_model}, user {settings.gemini_sim_model})")
    if args.out:
        with open(args.out, "w", encoding="utf-8") as f:
            json.dump([{"persona": r.persona, "passed": r.passed, "turns": r.turns,
                        "error": r.error, "checks": [c.__dict__ for c in r.checks],
                        "transcript": r.transcript} for r in results],
                      f, ensure_ascii=False, indent=2)
    sys.exit(0 if passed == len(results) else 1)


if __name__ == "__main__":
    main()
