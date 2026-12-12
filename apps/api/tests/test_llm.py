"""The Gemini adapter with a stubbed SDK client: validation, retry and error mapping."""

from types import SimpleNamespace

import pytest
from fastapi import HTTPException
from google.genai import errors
from nutrition_api import llm as llm_module
from nutrition_api.llm import GeminiLLM, LLMBusy, LLMError, Message
from nutrition_api.settings import settings
from pydantic import BaseModel


class Answer(BaseModel):
    reply: str


class StubModels:
    def __init__(self, results):
        self.results = list(results)
        self.calls = []

    def generate_content(self, **kwargs):
        self.calls.append(kwargs)
        result = self.results.pop(0)
        if isinstance(result, Exception):
            raise result
        return SimpleNamespace(text=result)


def gemini_with(results) -> tuple[GeminiLLM, StubModels]:
    llm = GeminiLLM(api_key="test-key", model="test-model")
    stub = StubModels(results)
    llm._client = SimpleNamespace(models=stub)
    return llm, stub


def test_valid_json_is_parsed_and_roles_mapped():
    llm, stub = gemini_with(['{"reply": "hi"}'])
    out = llm.complete("sys", [Message("agent", "hello"), Message("user", "hey")], Answer)
    assert out == Answer(reply="hi")
    call = stub.calls[0]
    assert [c.role for c in call["contents"]] == ["model", "user"]
    assert call["config"].system_instruction == "sys"
    assert call["config"].response_json_schema["properties"]["reply"]["type"] == "string"


def test_invalid_json_is_retried_once():
    llm, stub = gemini_with(["not json", '{"reply": "ok"}'])
    assert llm.complete("s", [Message("user", "x")], Answer).reply == "ok"
    llm, stub = gemini_with(["nope", '{"wrong": 1}'])
    with pytest.raises(LLMError, match="invalid Answer"):
        llm.complete("s", [Message("user", "x")], Answer)


@pytest.mark.parametrize(("code", "exc"), [(429, LLMBusy), (503, LLMBusy), (400, LLMError)])
def test_api_errors_are_mapped(code, exc):
    llm, _ = gemini_with([errors.APIError(code, {"error": {"message": "x"}})])
    with pytest.raises(exc):
        llm.complete("s", [Message("user", "x")], Answer)


def test_missing_key_is_a_clear_error(monkeypatch):
    monkeypatch.setattr(settings, "gemini_api_key", "")
    llm_module.gemini.cache_clear()
    with pytest.raises(LLMError, match="GEMINI_API_KEY"):
        llm_module.gemini()
    with pytest.raises(HTTPException) as err:
        llm_module.get_llm()
    assert err.value.status_code == 503
