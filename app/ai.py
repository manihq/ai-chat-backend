"""Talking to the AI model. Routes depend on `AIClient`, not on OpenAI directly,
so tests (and people without an API key) can use the mock instead."""

import logging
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
    def __init__(self, settings: Settings):
        if not settings.openai_api_key:
            raise AIServiceError("OPENAI_API_KEY is not set. Add it to .env or use AI_PROVIDER=mock.")
        self._client = OpenAI(api_key=settings.openai_api_key)
        self._model = settings.openai_model
        self._system_prompt = settings.system_prompt

    def reply(self, history: list[dict[str, str]]) -> str:
        messages = [{"role": "system", "content": self._system_prompt}, *history]
        try:
            completion = self._client.chat.completions.create(model=self._model, messages=messages)
        except OpenAIError as error:
            logger.exception("OpenAI request failed")
            raise AIServiceError("The AI service is unavailable right now. Please try again.") from error
        return (completion.choices[0].message.content or "").strip()


class MockAIClient:
    """Answers without calling any API. Handy for development and tests."""

    def reply(self, history: list[dict[str, str]]) -> str:
        last = history[-1]["content"] if history else ""
        return f"(mock reply) You said: {last}"


def get_ai_client(settings: Settings = Depends(get_settings)) -> AIClient:
    if settings.ai_provider.lower() == "mock":
        return MockAIClient()
    return OpenAIClient(settings)
