"""The one place the app talks to an LLM. Agents depend on the `LLM` protocol, so tests use a
scripted fake and the provider can change without touching agent code.

Every response is JSON validated against a Pydantic schema; a reply that fails validation
is retried once, then raised as LLMError. The LLM never produces calorie or nutrient
numbers: agents only ask it for words and for facts the user said.
"""

import copy
from dataclasses import dataclass
from functools import lru_cache
from typing import Any, Literal, Protocol, TypeVar

from pydantic import BaseModel, ValidationError

from .settings import settings

T = TypeVar("T", bound=BaseModel)


@dataclass(frozen=True)
class Message:
    role: Literal["user", "agent"]
    text: str


class LLMError(RuntimeError):
    """The model could not give a valid answer."""


class LLMBusy(LLMError):
    """Rate limit or provider outage: the user should try again shortly."""


class LLM(Protocol):
    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T: ...


def inline_schema(model: type[BaseModel]) -> dict[str, Any]:
    """Pydantic JSON schema with every $ref expanded in place.

    Structured-output support for $defs varies between model versions; a self-contained
    schema works everywhere. Our schemas are not recursive, so expansion terminates.
    """
    schema = model.model_json_schema()
    defs = schema.pop("$defs", {})

    def expand(node: Any) -> Any:
        if isinstance(node, dict):
            if "$ref" in node:
                target = copy.deepcopy(defs[node["$ref"].rsplit("/", 1)[-1]])
                rest = {k: v for k, v in node.items() if k != "$ref"}
                return expand({**target, **rest})
            return {k: expand(v) for k, v in node.items()}
        if isinstance(node, list):
            return [expand(v) for v in node]
        return node

    return expand(schema)


class GeminiLLM:
    def __init__(self, api_key: str, model: str, temperature: float = 0.4) -> None:
        from google import genai  # imported lazily: tests never need the SDK

        self._client = genai.Client(api_key=api_key)
        self._model = model
        self._temperature = temperature

    def complete(self, system: str, messages: list[Message], schema: type[T]) -> T:
        from google.genai import errors, types

        contents = [types.Content(role="user" if m.role == "user" else "model",
                                  parts=[types.Part(text=m.text)]) for m in messages]
        config = types.GenerateContentConfig(
            system_instruction=system, temperature=self._temperature,
            response_mime_type="application/json", response_json_schema=inline_schema(schema))
        last: Exception | None = None
        for _ in range(2):
            try:
                response = self._client.models.generate_content(
                    model=self._model, contents=contents, config=config)
            except errors.APIError as err:
                if err.code == 429 or (err.code or 0) >= 500:
                    raise LLMBusy(str(err)) from err
                raise LLMError(str(err)) from err
            try:
                return schema.model_validate_json(response.text or "")
            except ValidationError as err:
                last = err
        raise LLMError(f"invalid {schema.__name__} from model: {last}")


@lru_cache
def gemini(model: str | None = None) -> GeminiLLM:
    if not settings.gemini_api_key:
        raise LLMError("GEMINI_API_KEY is not set")
    return GeminiLLM(settings.gemini_api_key, model or settings.gemini_model)


def get_llm() -> LLM:
    """FastAPI dependency; tests override it with a scripted fake."""
    from fastapi import HTTPException, status

    try:
        return gemini()
    except LLMError as err:  # deployment problem, not the user's: say so plainly
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE,
                            "The dietitian chat isn't set up on this server yet.") from err
