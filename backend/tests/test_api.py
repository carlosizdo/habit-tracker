from datetime import date

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app

SECRET = "secreto-de-test-con-al-menos-32-bytes-de-largo"
TODAY = "2026-11-25"


def register(client: TestClient, email: str = "ana@ejemplo.com") -> dict:
    """Registra un usuario y devuelve la cabecera Authorization con su token."""
    r = client.post("/auth/register", json={"email": email, "password": "contraseña-larga"})
    assert r.status_code == 201, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture
def anon(tmp_path, store):
    """Cliente sin sesión. `store` viene de conftest.py: JSON y Postgres."""
    app = create_app(Settings(jwt_secret=SECRET, data_dir=tmp_path), store=store)
    with TestClient(app) as c:
        yield c


@pytest.fixture
def client(anon):
    """Cliente con la sesión de un usuario recién registrado."""
    anon.headers.update(register(anon))
    return anon


@pytest.fixture
def habit(client):
    return client.post("/habits", json={"name": "Leer", "emoji": "📚"}).json()


# ---------- auth ----------


def test_health_needs_no_token(anon):
    assert anon.get("/health").json() == {"status": "ok"}


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer mal"}])
def test_requests_without_valid_token_are_rejected(anon, headers):
    assert anon.get("/habits", headers=headers).status_code == 401


def test_missing_jwt_secret_env_fails(monkeypatch):
    monkeypatch.delenv("JWT_SECRET", raising=False)
    with pytest.raises(RuntimeError):
        Settings.from_env()


def test_habit_response_does_not_expose_owner(habit):
    assert "user_id" not in habit


# ---------- hábitos ----------


def test_create_and_list_habit(client, habit):
    assert habit["name"] == "Leer"
    assert habit["frequency"] == {"type": "daily", "times_per_week": None}
    assert [h["id"] for h in client.get("/habits").json()] == [habit["id"]]


def test_create_invalid_habit_returns_422(client):
    r = client.post("/habits", json={"name": "Gym", "frequency": {"type": "weekly"}})
    assert r.status_code == 422


def test_update_habit_partial(client, habit):
    r = client.patch(f"/habits/{habit['id']}", json={"name": "Leer 20 min", "emoji": None})
    assert r.status_code == 200
    body = r.json()
    assert body["name"] == "Leer 20 min"
    assert body["emoji"] is None
    assert body["created_at"] == habit["created_at"]


def test_update_with_invalid_value_returns_422(client, habit):
    assert client.patch(f"/habits/{habit['id']}", json={"name": None}).status_code == 422


def test_archive_and_unarchive(client, habit):
    client.post(f"/habits/{habit['id']}/archive")
    assert client.get("/habits").json() == []
    assert len(client.get("/habits", params={"include_archived": True}).json()) == 1

    client.post(f"/habits/{habit['id']}/unarchive")
    assert len(client.get("/habits").json()) == 1


def test_delete_habit(client, habit):
    assert client.delete(f"/habits/{habit['id']}").status_code == 204
    assert client.get(f"/habits/{habit['id']}").status_code == 404


def test_unknown_habit_returns_404(client):
    assert client.get("/habits/no-existe").status_code == 404
    assert client.put(f"/checks/no-existe/{TODAY}", json={"done": True}).status_code == 404


# ---------- checks ----------


def test_set_and_unset_check(client, habit):
    url = f"/checks/{habit['id']}/{TODAY}"
    assert client.put(url, json={"done": True}).json()["done"] is True
    client.put(url, json={"done": False})

    checks = client.get("/checks", params={"habit_id": habit["id"]}).json()
    assert checks == [{"habit_id": habit["id"], "date": TODAY, "done": False}]


def test_list_checks_by_range(client, habit):
    for day in ("2026-11-01", "2026-11-15", "2026-11-25"):
        client.put(f"/checks/{habit['id']}/{day}", json={"done": True})

    r = client.get("/checks", params={"start": "2026-11-10", "end": "2026-11-30"})
    assert [c["date"] for c in r.json()] == ["2026-11-15", "2026-11-25"]


def test_list_checks_invalid_range(client):
    r = client.get("/checks", params={"start": "2026-11-30", "end": "2026-11-01"})
    assert r.status_code == 422


def test_invalid_date_returns_422(client, habit):
    assert client.put(f"/checks/{habit['id']}/2026-13-01", json={"done": True}).status_code == 422


def test_deleting_habit_removes_checks(client, habit):
    client.put(f"/checks/{habit['id']}/{TODAY}", json={"done": True})
    client.delete(f"/habits/{habit['id']}")
    assert client.get("/checks").json() == []


# ---------- stats ----------


def test_habit_stats(client, habit):
    for day in ("2026-11-23", "2026-11-24", "2026-11-25"):
        client.put(f"/checks/{habit['id']}/{day}", json={"done": True})

    s = client.get(f"/habits/{habit['id']}/stats", params={"today": TODAY}).json()
    assert s["current_streak"] == 3
    assert s["best_streak"] == 3
    assert s["streak_unit"] == "days"


def test_all_stats_skips_archived(client, habit):
    other = client.post("/habits", json={"name": "Gym"}).json()
    client.post(f"/habits/{other['id']}/archive")

    stats = client.get("/stats", params={"today": TODAY}).json()
    assert [s["habit_id"] for s in stats] == [habit["id"]]


def test_today_defaults_to_configured_timezone(tmp_path):
    settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, timezone="Europe/Madrid")
    assert isinstance(settings.today(), date)


# ---------- CORS ----------


@pytest.mark.parametrize(
    "raw",
    ["habits.example.app", "https://habits.example.app/", " https://habits.example.app "],
)
def test_cors_origin_is_normalized(monkeypatch, raw):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("CORS_ORIGINS", f"{raw},http://localhost:5500")
    assert Settings.from_env().cors_origins == [
        "https://habits.example.app",
        "http://localhost:5500",
    ]


def test_cors_preflight_allows_frontend(tmp_path):
    settings = Settings(
        jwt_secret=SECRET, data_dir=tmp_path, cors_origins=["https://habits.example.app"]
    )
    r = TestClient(create_app(settings)).options(
        "/habits",
        headers={
            "Origin": "https://habits.example.app",
            "Access-Control-Request-Method": "GET",
            "Access-Control-Request-Headers": "authorization",
        },
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == "https://habits.example.app"


@pytest.mark.parametrize("origin", ["capacitor://localhost", "https://localhost"])
def test_cors_allows_the_native_app(tmp_path, origin):
    """La app de iOS (capacitor://) y la de Android (https://localhost)."""
    settings = Settings(
        jwt_secret=SECRET, data_dir=tmp_path, cors_origins=["https://habits.example.app"]
    )
    r = TestClient(create_app(settings)).options(
        "/auth/login",
        headers={"Origin": origin, "Access-Control-Request-Method": "POST"},
    )
    assert r.status_code == 200
    assert r.headers["access-control-allow-origin"] == origin


def test_cors_rejects_other_origins(tmp_path):
    settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, cors_origins=[])
    r = TestClient(create_app(settings)).options(
        "/auth/login",
        headers={"Origin": "https://otra-web.example", "Access-Control-Request-Method": "POST"},
    )
    assert "access-control-allow-origin" not in r.headers
