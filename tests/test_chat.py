from app.ai import AIServiceError, get_ai_client
from app.main import app
from tests.conftest import auth_header, register


def new_conversation(client, headers) -> int:
    response = client.post("/api/conversations", json={}, headers=headers)
    assert response.status_code == 201
    return response.json()["id"]


def test_create_list_and_delete_conversations(client):
    headers = auth_header(register(client))

    first = new_conversation(client, headers)
    second = new_conversation(client, headers)

    listed = client.get("/api/conversations", headers=headers).json()
    assert {c["id"] for c in listed} == {first, second}
    assert listed[0]["title"] == "New chat"

    assert client.delete(f"/api/conversations/{first}", headers=headers).status_code == 204
    remaining = client.get("/api/conversations", headers=headers).json()
    assert [c["id"] for c in remaining] == [second]


def test_create_conversation_with_a_title(client):
    headers = auth_header(register(client))
    response = client.post("/api/conversations", json={"title": "Trip plans"}, headers=headers)
    assert response.json()["title"] == "Trip plans"


def test_send_message_saves_both_sides_and_titles_the_chat(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)

    response = client.post(
        f"/api/chat/{conversation_id}/message",
        json={"content": "How do I learn Kotlin coroutines?"},
        headers=headers,
    )

    assert response.status_code == 200
    body = response.json()
    assert body["user_message"]["role"] == "user"
    assert body["assistant_message"]["role"] == "assistant"
    assert "How do I learn Kotlin coroutines?" in body["assistant_message"]["content"]
    assert body["conversation"]["title"] == "How do I learn Kotlin coroutines?"

    messages = client.get(f"/api/chat/{conversation_id}/messages", headers=headers).json()
    assert [m["role"] for m in messages] == ["user", "assistant"]


def test_history_is_kept_in_order(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)

    for text in ["one", "two", "three"]:
        client.post(f"/api/chat/{conversation_id}/message", json={"content": text}, headers=headers)

    messages = client.get(f"/api/chat/{conversation_id}/messages", headers=headers).json()
    assert [m["content"] for m in messages if m["role"] == "user"] == ["one", "two", "three"]


def test_users_cannot_see_each_others_chats(client):
    owner = auth_header(register(client, email="owner@example.com"))
    intruder = auth_header(register(client, email="intruder@example.com"))
    conversation_id = new_conversation(client, owner)

    assert client.get("/api/conversations", headers=intruder).json() == []
    assert client.get(f"/api/chat/{conversation_id}/messages", headers=intruder).status_code == 404
    assert client.post(
        f"/api/chat/{conversation_id}/message", json={"content": "hi"}, headers=intruder
    ).status_code == 404
    assert client.delete(f"/api/conversations/{conversation_id}", headers=intruder).status_code == 404


def test_empty_messages_are_rejected(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)
    response = client.post(f"/api/chat/{conversation_id}/message", json={"content": ""}, headers=headers)
    assert response.status_code == 422


def test_ai_failure_returns_502_and_saves_nothing(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)

    class FailingAI:
        def reply(self, history):
            raise AIServiceError("The AI service is unavailable right now. Please try again.")

    app.dependency_overrides[get_ai_client] = lambda: FailingAI()
    response = client.post(f"/api/chat/{conversation_id}/message", json={"content": "hi"}, headers=headers)

    assert response.status_code == 502
    assert "unavailable" in response.json()["detail"]
    assert client.get(f"/api/chat/{conversation_id}/messages", headers=headers).json() == []


def test_protected_routes_need_a_token(client):
    assert client.get("/api/conversations").status_code == 401
    assert client.post("/api/conversations", json={}).status_code == 401


def test_whitespace_only_messages_are_rejected(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)
    response = client.post(
        f"/api/chat/{conversation_id}/message", json={"content": " \n\t "}, headers=headers
    )
    assert response.status_code == 422


def test_rename_a_conversation(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)

    response = client.patch(
        f"/api/conversations/{conversation_id}", json={"title": "  Kotlin notes  "}, headers=headers
    )

    assert response.status_code == 200
    assert response.json()["title"] == "Kotlin notes"
    assert client.get("/api/conversations", headers=headers).json()[0]["title"] == "Kotlin notes"


def test_a_renamed_chat_keeps_its_title_after_the_first_message(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)
    client.patch(f"/api/conversations/{conversation_id}", json={"title": "Trip"}, headers=headers)

    response = client.post(
        f"/api/chat/{conversation_id}/message", json={"content": "Where to go?"}, headers=headers
    )

    assert response.json()["conversation"]["title"] == "Trip"


def test_rename_rejects_a_blank_title(client):
    headers = auth_header(register(client))
    conversation_id = new_conversation(client, headers)
    response = client.patch(f"/api/conversations/{conversation_id}", json={"title": "  "}, headers=headers)
    assert response.status_code == 422


def test_users_cannot_rename_each_others_chats(client):
    owner = auth_header(register(client, email="owner@example.com"))
    intruder = auth_header(register(client, email="intruder@example.com"))
    conversation_id = new_conversation(client, owner)

    response = client.patch(f"/api/conversations/{conversation_id}", json={"title": "Mine"}, headers=intruder)

    assert response.status_code == 404


def test_health_checks_the_database(client):
    assert client.get("/health").json() == {"status": "ok", "database": "ok"}
