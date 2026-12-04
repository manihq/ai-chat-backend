"""Talking to the AI model. Routes depend on `AIClient`, not on OpenAI directly,
so tests (and people without an API key) can use the mock instead."""

import logging
from functools import lru_cache
from typing import Protocol

from fastapi import Depends
from openai import OpenAI, OpenAIError

from app.config import Settings, get_settings

logger = logging.getLogger(__name__)


class AIServiceError(Exception):
    """Raised when the AI provider fails. Turned into a 502 response in main.py."""


class AIClient(Protocol):
    def reply(self, history: list[dict[str, str]]) -> str:
        """Takes the chat so far as [{"role": ..., "content": ...}] and returns the reply text."""
        ...


class OpenAIClient:
    def __init__(
        self,
        api_key: str,
        model: str,
        system_prompt: str,
        timeout: float = 40.0,
        max_retries: int = 1,
    ):
        if not api_key:
            raise AIServiceError("OPENAI_API_KEY is not set. Add it to .env or use AI_PROVIDER=mock.")
        # The SDK's default timeout is 10 minutes, far longer than any phone will wait.
        self._client = OpenAI(api_key=api_key, timeout=timeout, max_retries=max_retries)
        self._model = model
        self._system_prompt = system_prompt

    def reply(self, history: list[dict[str, str]]) -> str:
        messages = [{"role": "system", "content": self._system_prompt}, *history]
        try:
            completion = self._client.chat.completions.create(model=self._model, messages=messages)
        except OpenAIError as error:
            logger.exception("OpenAI request failed")
            raise AIServiceError("The AI service is unavailable right now. Please try again.") from error

        text = (completion.choices[0].message.content or "").strip() if completion.choices else ""
        if not text:
            # Saving an empty answer would leave a blank bubble in the chat forever.
            logger.warning("OpenAI returned an empty reply (model=%s)", self._model)
            raise AIServiceError("The AI didn't return an answer. Please try again.")
        return text


class MockAIClient:
    """Answers without calling any API. Handy for development and tests."""

    def reply(self, history: list[dict[str, str]]) -> str:
        last = history[-1]["content"] if history else ""
        return f"(mock reply) You said: {last}"


@lru_cache(maxsize=4)
def _openai_client(
    api_key: str, model: str, system_prompt: str, timeout: float, max_retries: int
) -> OpenAIClient:
    # One client per configuration, reused across requests so its HTTP connection
    # pool is kept instead of being rebuilt for every message.
    return OpenAIClient(api_key, model, system_prompt, timeout, max_retries)


def get_ai_client(settings: Settings = Depends(get_settings)) -> AIClient:
    if settings.ai_provider.lower() == "mock":
        return MockAIClient()
    return _openai_client(
        settings.openai_api_key,
        settings.openai_model,
        settings.system_prompt,
        settings.ai_timeout_seconds,
        settings.ai_max_retries,
    )
