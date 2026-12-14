"""Minimal client for an OpenAI-compatible chat endpoint (local Ollama).

Providers differ only by base URL, API key and model, so a second one can be
added without changing the callers.
"""

import json
import re
from typing import Any

import httpx

from app.core.config import settings


class LLMError(Exception):
    """The model answered, but not with something usable."""


class LLMUnavailable(LLMError):
    """The model could not be reached."""


class LLMClient:
    def __init__(
        self,
        base_url: str,
        model: str,
        api_key: str | None = None,
        transport: httpx.BaseTransport | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.model = model
        self._headers = {"Authorization": f"Bearer {api_key}"} if api_key else {}
        self._transport = transport

    def chat_json(self, system: str, user: str, schema: dict[str, Any]) -> Any:
        """One completion constrained to `schema`, returned as parsed JSON."""
        payload = {
            "model": self.model,
            "temperature": 0,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "response_format": {
                "type": "json_schema",
                "json_schema": {"name": "answer", "strict": True, "schema": schema},
            },
        }
        # Local models are slow to load and to answer, but quick to refuse.
        timeout = httpx.Timeout(300, connect=5)
        try:
            with httpx.Client(timeout=timeout, transport=self._transport) as client:
                response = client.post(
                    f"{self.base_url}/v1/chat/completions",
                    json=payload,
                    headers=self._headers,
                )
        except httpx.HTTPError as error:
            raise LLMUnavailable(
                f"The local AI at {self.base_url} is not reachable."
            ) from error

        if response.is_error:
            raise LLMError(
                f"The local AI answered with HTTP {response.status_code} "
                f"(model {self.model})."
            )
        try:
            choice = response.json()["choices"][0]
            content = choice["message"]["content"]
            if choice.get("finish_reason") == "length":
                raise LLMError("The local AI's answer was cut short.")
            content = re.sub(r"<think>.*?</think>", "", content, flags=re.DOTALL)
            return json.loads(content)
        except (ValueError, KeyError, IndexError, TypeError) as error:
            raise LLMError("The local AI's answer could not be read.") from error


def get_llm() -> LLMClient:
    return LLMClient(base_url=settings.LLM_BASE_URL, model=settings.LLM_MODEL)
