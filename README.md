# AI Chat Backend

[![Tests](https://github.com/manihq/ai-chat-backend/actions/workflows/test.yml/badge.svg)](https://github.com/manihq/ai-chat-backend/actions/workflows/test.yml)

A small REST API for an AI chat app, built with **FastAPI**, **SQLite** and the **OpenAI API**. Users register, log in with a JWT, create chats, send messages and get AI replies, and see their history. Each user can only see their own chats.

The Android client lives in a separate repo: [ai-chat-android](https://github.com/manihq/ai-chat-android).

## Run it locally

You need Python 3.10 or newer.

```bash
git clone https://github.com/manihq/ai-chat-backend.git
cd ai-chat-backend

python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt

cp .env.example .env             # then edit .env (see below)
uvicorn app.main:app --reload --host 0.0.0.0 --port 8000
```

Open **http://localhost:8000/docs** for interactive API docs. Click **Authorize** and paste a token from `/api/auth/login` to try the protected endpoints.

### Configuration (`.env`)

| Variable | What it's for |
|---|---|
| `JWT_SECRET` | Signs login tokens. Use a long random string. |
| `AI_PROVIDER` | `openai` for real answers, or `mock` to try everything without an API key |
| `OPENAI_API_KEY` | Your key from platform.openai.com |
| `OPENAI_MODEL` | Defaults to `gpt-4o-mini` |
| `DATABASE_URL` | Defaults to `sqlite:///./chat.db` |
| `ACCESS_TOKEN_EXPIRE_MINUTES` | Token lifetime, default one week |
| `AI_TIMEOUT_SECONDS`, `AI_MAX_RETRIES` | How long one AI request may take (default 40 s) and how often it's retried (default 1) |
| `HISTORY_LIMIT` | How many earlier messages are sent to the model as context (default 20) |
| `LOGIN_MAX_FAILURES`, `LOGIN_WINDOW_SECONDS` | Failed logins allowed per email and IP before a short lockout (default 5 per 300 s) |

The SQLite database file is created on first start. The server logs a warning at startup if `JWT_SECRET` is still the placeholder.

## Run it with Docker

```bash
docker build -t ai-chat-backend .
docker run -p 8000:8000 --env-file .env -v ai-chat-data:/data ai-chat-backend
```

The database is kept in the `ai-chat-data` volume, so it survives container restarts. `GET /health` checks that the database answers and is used as the container's health check.

## API

All endpoints except register and login need the header `Authorization: Bearer <access_token>`.

| Method | Path | Body | Returns |
|---|---|---|---|
| `POST` | `/api/auth/register` | `{email, password, name}` | `201` `{access_token, token_type, user}` |
| `POST` | `/api/auth/login` | `{email, password}` | `200` `{access_token, token_type, user}` |
| `GET` | `/api/auth/me` | | `{id, email, name, created_at}` |
| `POST` | `/api/conversations` | `{title?}` | `201` conversation |
| `GET` | `/api/conversations` | | conversations, most recently used first |
| `PATCH` | `/api/conversations/{id}` | `{title}` | renamed conversation |
| `DELETE` | `/api/conversations/{id}` | | `204` |
| `POST` | `/api/chat/{conversation_id}/message` | `{content}` | `{user_message, assistant_message, conversation}` |
| `GET` | `/api/chat/{conversation_id}/messages` | | messages, oldest first |

A conversation looks like `{id, title, created_at, updated_at}` and a message like `{id, role, content, created_at}`, where `role` is `"user"` or `"assistant"`. A new chat is titled from its first message unless it was named or renamed first. Timestamps are ISO 8601 in UTC (ending in `Z`). Text fields are trimmed, and blank messages, names and titles are rejected.

### Errors

Every error is JSON with a `detail` field:

| Status | When |
|---|---|
| `401` | Missing, invalid or expired token; wrong email or password |
| `404` | Conversation doesn't exist **or belongs to someone else** |
| `409` | Email already registered |
| `422` | Invalid input (`detail` is a list of field errors) |
| `429` | Too many failed logins for this email from this IP; the `Retry-After` header says how many seconds to wait |
| `502` | The AI provider failed, timed out or returned an empty answer. Nothing is saved, so the chat isn't left with an unanswered message. |

## Project structure

```
app/
├── main.py          app setup, routers, error handlers
├── config.py        settings from .env
├── database.py      SQLAlchemy engine and session
├── models.py        User, Conversation, Message tables
├── schemas.py       request/response models (the JSON contract)
├── security.py      password hashing, JWT, current-user dependency
├── ai.py            OpenAI client + mock client behind one interface
├── rate_limit.py    in-memory limit on failed logins
└── routers/
    ├── auth.py
    ├── conversations.py
    └── chat.py
tests/               API and unit tests with an in-memory database and the mock AI
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest
ruff check .     # lint, also run in CI
```

The tests use an in-memory SQLite database and the mock AI, so they need neither an API key nor a network connection.

## Connecting from the Android emulator

The emulator reaches your computer at `10.0.2.2`, so the app's base URL is `http://10.0.2.2:8000/`. On a physical phone, use your computer's LAN IP (e.g. `http://192.168.1.20:8000/`) and start uvicorn with `--host 0.0.0.0`.

## License

MIT
