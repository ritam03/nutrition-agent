"""Deterministic parser for short meal descriptions: 'Lunch: 2 roti, 1 katori dal, bhindi'.

The LLM agents (M4/M6) will also extract items, but this parser is the fast path for quick
logging and the reference the agents are tested against. It never guesses nutrients.
"""

import re
from dataclasses import dataclass

from .text import normalize
from .units import FILLERS, NUMBER_WORDS, UNIT_SYNONYMS

_MEAL_LABEL = re.compile(
    r"^\s*(breakfast|lunch|dinner|snacks?|evening snack|mid ?morning|late night|nashta|"
    r"nasta|tiffin|জলখাবার|নাস্তা|नाश्ता|दोपहर|रात)\s*[:\-–]\s*", re.I)
_SEPARATORS = re.compile(
    r"\s*(?:,|;|\+|&|\n|\band\b|\baur\b|\bplus\b|\bwith\b|\b(?:ke )?saath\b|\bsath\b|"
    r"और|के साथ|আর|দিয়ে)\s*", re.I)
# Times are not quantities: "samosa at 5", "chai at 5:30 pm"
_TIME = re.compile(r"\b(?:at|around|@)\s*\d{1,2}(?:[:.]\d{2})?\s*(?:am|pm)?\b", re.I)
_GLUED = re.compile(r"^(\d+(?:\.\d+)?)([a-z]+)$")  # 200g, 250ml, 2pcs
_TIMES = re.compile(r"^x(\d+(?:\.\d+)?)$")
_FRACTION = re.compile(r"^(\d+)/(\d+)$")
_NUMBER = re.compile(r"^\d+(?:\.\d+)?$")


@dataclass(frozen=True)
class ParsedItem:
    raw: str
    quantity: float
    unit: str | None  # canonical unit, or None when the user gave none
    food_text: str
    quantity_given: bool = True  # False when the user gave no number (quantity then 1)


def _as_number(token: str) -> float | None:
    if _NUMBER.match(token):
        return float(token)
    m = _FRACTION.match(token)
    if m and int(m.group(2)) != 0:
        return int(m.group(1)) / int(m.group(2))
    return NUMBER_WORDS.get(token)


def _split_glued(tokens: list[str]) -> list[str]:
    out: list[str] = []
    for t in tokens:
        m = _GLUED.match(t)
        times = _TIMES.match(t)
        if times:  # "x2" -> "2"
            out.append(times.group(1))
        elif m and m.group(2) in UNIT_SYNONYMS:
            out.extend([m.group(1), m.group(2)])
        else:
            out.append(t)
    return out


def _take_quantity(tokens: list[str]) -> tuple[float | None, list[str]]:
    """Read '1 1/2', '1.5', 'one and a half', 'dedh' etc. from the front of tokens."""
    if not tokens:
        return None, tokens
    first = _as_number(tokens[0])
    if first is None:
        return None, tokens
    rest = tokens[1:]
    # "1 1/2"
    if rest and _FRACTION.match(rest[0]) and first >= 1:
        return first + (_as_number(rest[0]) or 0), rest[1:]
    # "one and a half": the 'and' was already used as a separator, so handle "one half"
    if rest and rest[0] == "half" and first >= 1:
        return first + 0.5, rest[1:]
    # "a" / "an" only count as 1 when something follows
    if tokens[0] in ("a", "an") and not rest:
        return None, tokens
    return first, rest


def _take_unit(tokens: list[str]) -> tuple[str | None, list[str]]:
    if tokens and tokens[0] in UNIT_SYNONYMS:
        return UNIT_SYNONYMS[tokens[0]], tokens[1:]
    return None, tokens


def parse_item(segment: str) -> ParsedItem | None:
    tokens = _split_glued(normalize(segment).split())
    if not tokens:
        return None
    qty, tokens = _take_quantity(tokens)
    unit, tokens = _take_unit(tokens)
    if qty is None and unit is None and len(tokens) >= 2:
        # Trailing form: "dal 1 katori", "roti 2", "roti x2"
        tail_qty, tail = None, tokens
        for i in range(len(tokens) - 1, 0, -1):
            q, rest = _take_quantity(tokens[i:])
            if q is not None:
                u, rest = _take_unit(rest)
                if not rest:
                    tail_qty, unit, tail = q, u, tokens[:i]
                break
        qty, tokens = tail_qty, tail
    food = [t for t in tokens if t not in FILLERS]
    if not food:
        return None
    return ParsedItem(raw=segment.strip(), quantity=qty if qty is not None else 1.0,
                      unit=unit, food_text=" ".join(food), quantity_given=qty is not None)


def parse_meal_text(text: str) -> list[ParsedItem]:
    text = _TIME.sub(" ", _MEAL_LABEL.sub("", text))
    items = (parse_item(seg) for seg in _SEPARATORS.split(text) if seg and seg.strip())
    return [i for i in items if i is not None]
