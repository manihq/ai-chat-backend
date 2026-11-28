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
