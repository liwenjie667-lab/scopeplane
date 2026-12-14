"""LLM provider adapters. Any OpenAI-compatible /chat/completions endpoint works."""

from __future__ import annotations

import json
import os
import time
from dataclasses import dataclass
from typing import Any, Protocol

import httpx

from .config import ProviderSettings


class ProviderError(RuntimeError):
    """Raised when an LLM provider call fails."""


@dataclass
class LLMResponse:
    text: str
    prompt_tokens: int = 0
    completion_tokens: int = 0


class Provider(Protocol):
    name: str

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse:
        """Return the model response for the given chat messages."""


class MockProvider:
    """Deterministic provider returning scripted JSON actions (tests and demos)."""

    name = "mock"

    def __init__(self, script: list[dict[str, Any]] | None = None) -> None:
        if script is None:
            script = [
                {"action": "finish", "summary": "Mock provider finished without running tools."}
            ]
        self._script = [dict(item) for item in script]

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse:
        del messages
        if self._script:
            action = self._script.pop(0)
        else:
            action = {"action": "finish", "summary": "Mock script exhausted."}
        return LLMResponse(
            text=json.dumps(action, ensure_ascii=False),
            prompt_tokens=32,
            completion_tokens=32,
        )


class OpenAICompatibleProvider:
    """Minimal OpenAI-compatible client built on httpx."""

    name = "openai-compatible"

    def __init__(self, settings: ProviderSettings) -> None:
        self.settings = settings
        self.base_url = settings.base_url.rstrip("/")
        self.api_key = os.getenv(settings.api_key_env) if settings.api_key_env else None

    @property
    def endpoint(self) -> str:
        if self.base_url.endswith("/chat/completions"):
            return self.base_url
        return f"{self.base_url}/chat/completions"

    def _is_local(self) -> bool:
        return any(host in self.base_url for host in ("127.0.0.1", "localhost", "0.0.0.0", "[::1]"))

    def _headers(self) -> dict[str, str]:
        headers = {
            "Content-Type": "application/json",
            "User-Agent": "scopeplane/0.1.0",
        }
        if self.api_key:
            headers["Authorization"] = f"Bearer {self.api_key}"
        return headers

    def _payload(self, messages: list[dict[str, str]]) -> dict[str, Any]:
        payload: dict[str, Any] = {
            "model": self.settings.model,
            "messages": messages,
            "temperature": self.settings.temperature,
            "max_tokens": self.settings.max_tokens,
        }
        if self.settings.json_mode:
            payload["response_format"] = {"type": "json_object"}
        return payload

    def complete(self, messages: list[dict[str, str]]) -> LLMResponse:
        if not self.api_key and not self._is_local():
            raise ProviderError(
                f"API key environment variable '{self.settings.api_key_env}' is not set."
            )

        payload = self._payload(messages)
        headers = self._headers()
        last_error = "provider request failed"

        for attempt in range(self.settings.max_retries + 1):
            try:
                with httpx.Client(timeout=self.settings.timeout_seconds) as client:
                    response = client.post(self.endpoint, headers=headers, json=payload)
                if response.status_code >= 400:
                    last_error = f"HTTP {response.status_code}: {response.text[:500]}"
                    retryable = response.status_code in {408, 409, 425, 429, 500, 502, 503, 504}
                    if retryable and attempt < self.settings.max_retries:
                        time.sleep(min(2.0 * (attempt + 1), 5.0))
                        continue
                    raise ProviderError(last_error)
                return self._parse_response(response.json())
            except httpx.HTTPError as exc:
                last_error = f"{exc.__class__.__name__}: {exc}"
                if attempt < self.settings.max_retries:
                    time.sleep(min(2.0 * (attempt + 1), 5.0))
                    continue
                raise ProviderError(last_error) from exc

        raise ProviderError(last_error)

    @staticmethod
    def _parse_response(data: dict[str, Any]) -> LLMResponse:
        choices = data.get("choices") or []
        if not choices:
            raise ProviderError("Provider returned no choices.")
        message = choices[0].get("message") or {}
        content = message.get("content")
        if isinstance(content, list):
            content = "".join(
                str(part.get("text", "")) for part in content if isinstance(part, dict)
            )
        if not isinstance(content, str) or not content.strip():
            raise ProviderError("Provider returned empty content.")
        usage = data.get("usage") or {}
        return LLMResponse(
            text=content,
            prompt_tokens=int(usage.get("prompt_tokens") or 0),
            completion_tokens=int(usage.get("completion_tokens") or 0),
        )


def build_provider(
    settings: ProviderSettings,
    script: list[dict[str, Any]] | None = None,
) -> Provider:
    """Build a provider from settings."""

    provider_type = settings.type.strip().lower()
    if provider_type == "mock":
        return MockProvider(script)
    if provider_type in {"openai", "openai-compatible", "deepseek", "ollama", "local"}:
        return OpenAICompatibleProvider(settings)
    raise ProviderError(f"Unsupported provider type: {settings.type}")
