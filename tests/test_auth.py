from tests.conftest import auth_header, register


def test_register_returns_a_token_and_the_user(client):
    response = client.post(
        "/api/auth/register",
        json={"email": "Arun@Example.com", "password": "secret123", "name": "Arun"},
    )

    assert response.status_code == 201
    body = response.json()
    assert body["token_type"] == "bearer"
    assert body["access_token"]
    assert body["user"]["email"] == "arun@example.com"


def test_register_rejects_a_duplicate_email(client):
    register(client)
    response = client.post(
        "/api/auth/register",
        json={"email": "arun@example.com", "password": "another123", "name": "Someone"},
    )
    assert response.status_code == 409


def test_register_validates_input(client):
    response = client.post(
        "/api/auth/register", json={"email": "not-an-email", "password": "short", "name": ""}
    )
    assert response.status_code == 422


def test_login_with_correct_password(client):
    register(client)
    response = client.post(
        "/api/auth/login", json={"email": "arun@example.com", "password": "secret123"}
    )
    assert response.status_code == 200
    assert response.json()["access_token"]


def test_login_with_wrong_password(client):
    register(client)
    response = client.post(
        "/api/auth/login", json={"email": "arun@example.com", "password": "wrong-password"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_me_returns_the_current_user(client):
    token = register(client)
    response = client.get("/api/auth/me", headers=auth_header(token))
    assert response.status_code == 200
    assert response.json()["name"] == "Arun"


def test_me_requires_a_valid_token(client):
    assert client.get("/api/auth/me").status_code == 401
    assert client.get("/api/auth/me", headers=auth_header("garbage")).status_code == 401


def test_register_rejects_a_blank_name(client):
    response = client.post(
        "/api/auth/register", json={"email": "arun@example.com", "password": "secret123", "name": "   "}
    )
    assert response.status_code == 422


def test_register_trims_the_name(client):
    response = client.post(
        "/api/auth/register", json={"email": "arun@example.com", "password": "secret123", "name": "  Arun  "}
    )
    assert response.json()["user"]["name"] == "Arun"


def test_register_rejects_passwords_bcrypt_would_truncate(client):
    # 30 characters, but 90 bytes in UTF-8: over bcrypt's 72-byte limit.
    response = client.post(
        "/api/auth/register", json={"email": "arun@example.com", "password": "é" * 45, "name": "Arun"}
    )
    assert response.status_code == 422


def test_login_with_unknown_email_gives_the_same_error(client):
    response = client.post(
        "/api/auth/login", json={"email": "nobody@example.com", "password": "secret123"}
    )
    assert response.status_code == 401
    assert response.json()["detail"] == "Incorrect email or password"


def test_login_is_blocked_after_repeated_failures(client):
    register(client)
    wrong = {"email": "arun@example.com", "password": "wrong-password"}
    for _ in range(5):
        assert client.post("/api/auth/login", json=wrong).status_code == 401

    blocked = client.post("/api/auth/login", json={"email": "arun@example.com", "password": "secret123"})

    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


def test_a_successful_login_resets_the_failure_count(client):
    register(client)
    wrong = {"email": "arun@example.com", "password": "wrong-password"}
    right = {"email": "arun@example.com", "password": "secret123"}
    for _ in range(4):
        client.post("/api/auth/login", json=wrong)
    assert client.post("/api/auth/login", json=right).status_code == 200

    for _ in range(4):
        assert client.post("/api/auth/login", json=wrong).status_code == 401
    assert client.post("/api/auth/login", json=right).status_code == 200


def test_timestamps_are_utc(client):
    token = register(client)
    created_at = client.get("/api/auth/me", headers=auth_header(token)).json()["created_at"]
    assert created_at.endswith("Z") or created_at.endswith("+00:00")
