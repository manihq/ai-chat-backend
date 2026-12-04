from types import SimpleNamespace

import pytest

from app.ai import AIServiceError, OpenAIClient


class FakeCompletions:
    def __init__(self, content):
        self.content = content
        self.sent = None

    def create(self, model, messages):
        self.sent = messages
        choice = SimpleNamespace(message=SimpleNamespace(content=self.content))
        return SimpleNamespace(choices=[choice])


def client_answering(content) -> tuple[OpenAIClient, FakeCompletions]:
    client = OpenAIClient(api_key="sk-test", model="gpt-test", system_prompt="Be brief.")
    completions = FakeCompletions(content)
    client._client = SimpleNamespace(chat=SimpleNamespace(completions=completions))
    return client, completions


def test_sends_the_system_prompt_first():
    client, completions = client_answering("  Hello!  ")

    assert client.reply([{"role": "user", "content": "Hi"}]) == "Hello!"
    assert completions.sent[0] == {"role": "system", "content": "Be brief."}
    assert completions.sent[1] == {"role": "user", "content": "Hi"}


@pytest.mark.parametrize("content", [None, "", "   "])
def test_an_empty_reply_is_an_error(content):
    client, _ = client_answering(content)
    with pytest.raises(AIServiceError):
        client.reply([{"role": "user", "content": "Hi"}])


def test_a_missing_api_key_is_an_error():
    with pytest.raises(AIServiceError):
        OpenAIClient(api_key="", model="gpt-test", system_prompt="")
