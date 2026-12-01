"""Registro, login, tokens y aislamiento entre usuarios (con JSON y Postgres)."""

from datetime import timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security import create_access_token, hash_password, verify_password

SECRET = "secreto-de-test"
PASSWORD = "contraseña-larga"
DAY = "2026-11-25"


@pytest.fixture
def client(tmp_path, store):
    app = create_app(Settings(jwt_secret=SECRET, data_dir=tmp_path), store=store)
    with TestClient(app) as c:
        yield c


def register(client, email="ana@ejemplo.com", password=PASSWORD):
    return client.post("/auth/register", json={"email": email, "password": password})


def bearer(response) -> dict:
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


# ---------- contraseñas y tokens ----------


def test_password_hash_is_not_the_password_and_verifies():
    h = hash_password(PASSWORD)
    assert PASSWORD not in h
    assert h.startswith("$argon2id$")
    assert verify_password(PASSWORD, h)
    assert not verify_password("otra", h)
    assert not verify_password(PASSWORD, None)  # usuario inexistente
    assert not verify_password(PASSWORD, "!")  # usuario demo, sin contraseña


# ---------- registro ----------


def test_register_returns_token_and_user(client):
    r = register(client, email="Ana@Ejemplo.com")
    assert r.status_code == 201
    body = r.json()
    assert body["token_type"] == "bearer"
    assert body["user"]["email"] == "ana@ejemplo.com"
    assert body["user"]["is_demo"] is False
    assert "password_hash" not in body["user"]

    me = client.get("/auth/me", headers=bearer(r))
    assert me.json()["email"] == "ana@ejemplo.com"


def test_register_duplicate_email_returns_409(client):
    register(client)
    assert register(client, email="ANA@ejemplo.com").status_code == 409


@pytest.mark.parametrize(
    "body",
    [
        {"email": "no-es-un-email", "password": PASSWORD},
        {"email": "ana@ejemplo.com", "password": "corta"},
        {"email": "ana@ejemplo.com"},
    ],
)
def test_register_validates_input(client, body):
    assert client.post("/auth/register", json=body).status_code == 422


# ---------- login ----------


def test_login_with_correct_password(client):
    register(client)
    r = client.post("/auth/login", json={"email": "ANA@ejemplo.com", "password": PASSWORD})
    assert r.status_code == 200
    assert client.get("/habits", headers=bearer(r)).status_code == 200


@pytest.mark.parametrize(
    "email,password",
    [("ana@ejemplo.com", "incorrecta"), ("nadie@ejemplo.com", PASSWORD)],
)
def test_login_failures_return_the_same_401(client, email, password):
    register(client)
    r = client.post("/auth/login", json={"email": email, "password": password})
    assert r.status_code == 401
    # Mismo mensaje exista o no el email: no se revela quién está registrado
    assert r.json()["detail"] == "Email o contraseña incorrectos"


# ---------- tokens ----------


def test_expired_token_is_rejected(client, store):
    user_id = register(client).json()["user"]["id"]
    token, _ = create_access_token(user_id, SECRET, timedelta(seconds=-1))
    r = client.get("/habits", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401


def test_token_signed_with_another_secret_is_rejected(client):
    user_id = register(client).json()["user"]["id"]
    token, _ = create_access_token(user_id, "otro-secreto", timedelta(days=1))
    assert client.get("/habits", headers={"Authorization": f"Bearer {token}"}).status_code == 401


# ---------- aislamiento entre usuarios ----------


@pytest.fixture
def two_users(client):
    """Ana tiene un hábito con un check; Bob no tiene nada."""
    ana = bearer(register(client, "ana@ejemplo.com"))
    bob = bearer(register(client, "bob@ejemplo.com"))
    habit = client.post("/habits", json={"name": "De Ana"}, headers=ana).json()
    client.put(f"/checks/{habit['id']}/{DAY}", json={"done": True}, headers=ana)
    return ana, bob, habit["id"]


def test_lists_only_show_own_data(client, two_users):
    ana, bob, _ = two_users
    assert client.get("/habits?include_archived=true", headers=bob).json() == []
    assert client.get("/checks", headers=bob).json() == []
    assert client.get("/stats", headers=bob).json() == []
    assert len(client.get("/habits", headers=ana).json()) == 1


@pytest.mark.parametrize(
    "method,path,body",
    [
        ("GET", "/habits/{id}", None),
        ("PATCH", "/habits/{id}", {"name": "Robado"}),
        ("POST", "/habits/{id}/archive", None),
        ("POST", "/habits/{id}/unarchive", None),
        ("DELETE", "/habits/{id}", None),
        ("GET", "/habits/{id}/stats", None),
        ("PUT", "/checks/{id}/" + DAY, {"done": False}),
    ],
)
def test_cannot_read_or_modify_another_users_habit(client, two_users, method, path, body):
    ana, bob, habit_id = two_users
    r = client.request(method, path.format(id=habit_id), json=body, headers=bob)
    assert r.status_code == 404  # 404 y no 403: ni siquiera se revela que existe

    # El hábito de Ana sigue intacto
    habit = client.get(f"/habits/{habit_id}", headers=ana).json()
    assert habit["name"] == "De Ana"
    assert habit["archived"] is False
    checks = client.get("/checks", headers=ana).json()
    assert checks == [{"habit_id": habit_id, "date": DAY, "done": True}]


def test_checks_filter_by_other_users_habit_returns_nothing(client, two_users):
    _, bob, habit_id = two_users
    assert client.get(f"/checks?habit_id={habit_id}", headers=bob).json() == []
