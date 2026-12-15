import httpx
import pytest

from app.llm import LLMClient, LLMError, LLMPromptTooLong
from tests.conftest import FakeLLM


def client(llm: FakeLLM, context_tokens: int) -> LLMClient:
    transport = httpx.MockTransport(llm.handle)
    return LLMClient("http://llm.test", "test-model", None, context_tokens, transport)


def test_a_prompt_that_does_not_fit_is_not_sent(llm: FakeLLM) -> None:
    with pytest.raises(LLMPromptTooLong):
        client(llm, 4096).chat_json("", "x" * 12_000, {})
    assert llm.requests == []
    client(llm, 32_768).chat_json("", "x" * 12_000, {})


def test_a_smaller_context_in_ollama_is_noticed(llm: FakeLLM) -> None:
    llm.loaded_context = 4096
    with pytest.raises(LLMError, match="4,096"):
        client(llm, 32_768).chat_json("", "x" * 12_000, {})
    client(llm, 32_768).chat_json("", "short", {})
