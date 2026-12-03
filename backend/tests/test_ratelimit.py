import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.ratelimit import SlidingWindowLimiter

SECRET = "secreto-de-test-con-al-menos-32-bytes-de-largo"


class FakeClock:
    def __init__(self):
        self.now = 0.0

    def __call__(self):
        return self.now


# ---------- limitador ----------


def test_limiter_blocks_after_limit_and_recovers():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=clock)

    assert limiter.hit("ip") is True
    assert limiter.hit("ip") is True
    assert limiter.hit("ip") is False  # tercera dentro del minuto
    assert limiter.hit("otra-ip") is True  # cada IP lleva su cuenta

    clock.now = 60.0  # pasa la ventana
    assert limiter.hit("ip") is True


def test_limiter_window_slides():
    clock = FakeClock()
    limiter = SlidingWindowLimiter(limit=2, window_seconds=60, clock=clock)
    limiter.hit("ip")  # t=0
    clock.now = 30.0
    limiter.hit("ip")  # t=30
    clock.now = 59.0
    assert limiter.hit("ip") is False
    clock.now = 60.0  # la de t=0 ya salió de la ventana
    assert limiter.hit("ip") is True


def test_is_full_does_not_count_as_a_hit():
    limiter = SlidingWindowLimiter(limit=1)
    assert limiter.is_full("ip") is False
    assert limiter.is_full("ip") is False
    limiter.hit("ip")
    assert limiter.is_full("ip") is True


# ---------- API ----------


@pytest.fixture
def make_client(tmp_path):
    def _make(**limits):
        settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, **limits)
        return TestClient(create_app(settings))

    return _make


def register(client) -> dict:
    r = client.post("/auth/register", json={"email": "ana@ejemplo.com", "password": "12345678"})
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


def test_too_many_requests_returns_429(make_client):
    client = make_client(rate_limit_per_minute=3)
    auth = register(client)
    for _ in range(3):
        assert client.get("/habits", headers=auth).status_code == 200

    r = client.get("/habits", headers=auth)
    assert r.status_code == 429
    assert r.headers["Retry-After"] == "60"


def test_repeated_bad_tokens_are_blocked_even_with_the_right_one(make_client):
    client = make_client(auth_failures_per_minute=2)
    auth = register(client)
    bad = {"Authorization": "Bearer mal"}
    assert client.get("/habits", headers=bad).status_code == 401
    assert client.get("/habits", headers=bad).status_code == 401

    # Tras 2 fallos, esta IP queda bloqueada un minuto aunque acierte
    assert client.get("/habits", headers=bad).status_code == 429
    assert client.get("/habits", headers=auth).status_code == 429


def test_repeated_bad_logins_are_blocked(make_client):
    client = make_client(auth_failures_per_minute=2)
    register(client)
    wrong = {"email": "ana@ejemplo.com", "password": "incorrecta"}
    right = {"email": "ana@ejemplo.com", "password": "12345678"}
    assert client.post("/auth/login", json=wrong).status_code == 401
    assert client.post("/auth/login", json=wrong).status_code == 401
    assert client.post("/auth/login", json=right).status_code == 429


def test_signups_are_limited(make_client):
    client = make_client(signups_per_minute=2)
    for i in range(2):
        body = {"email": f"u{i}@ejemplo.com", "password": "12345678"}
        assert client.post("/auth/register", json=body).status_code == 201
    body = {"email": "u9@ejemplo.com", "password": "12345678"}
    assert client.post("/auth/register", json=body).status_code == 429


def test_health_is_not_rate_limited(make_client):
    client = make_client(rate_limit_per_minute=1)
    for _ in range(5):
        assert client.get("/health").status_code == 200


def test_rate_limit_settings_from_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("RATE_LIMIT_PER_MINUTE", "120")
    monkeypatch.setenv("AUTH_FAILURES_PER_MINUTE", "5")
    monkeypatch.setenv("SIGNUPS_PER_MINUTE", "3")
    s = Settings.from_env()
    assert (s.rate_limit_per_minute, s.auth_failures_per_minute, s.signups_per_minute) == (
        120,
        5,
        3,
    )


# ---------- IP real del cliente (no se puede falsificar con X-Forwarded-For) ----------


def demo_status_codes(client, headers_per_request):
    return [client.post("/auth/demo", headers=h).status_code for h in headers_per_request]


def test_spoofed_x_forwarded_for_does_not_bypass_the_limit(make_client):
    # Sin proxy (local / tests): cuenta la IP de la conexión, no la cabecera
    client = make_client(signups_per_minute=5)
    codes = demo_status_codes(client, [{"X-Forwarded-For": f"1.2.3.{i}"} for i in range(7)])
    assert codes[:5] == [201] * 5
    assert codes[5] == 429  # la 6.ª
    assert codes[6] == 429


def test_behind_cloudflare_uses_cf_connecting_ip(make_client):
    # Como en Render: X-Forwarded-For lo controla el cliente, CF-Connecting-IP no
    client = make_client(signups_per_minute=5, client_ip_header="cf-connecting-ip")
    same_client = [
        {
            "X-Forwarded-For": f"9.9.9.{i}, 62.82.0.1, 104.22.0.1, 10.0.0.1",
            "CF-Connecting-IP": "62.82.0.1",
        }
        for i in range(7)
    ]
    codes = demo_status_codes(client, same_client)
    assert codes[5] == 429

    # Otro cliente real (otra CF-Connecting-IP) tiene su propio límite
    other = demo_status_codes(client, [{"CF-Connecting-IP": "80.80.0.1"}])
    assert other == [201]


def test_client_ip_header_from_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("CLIENT_IP_HEADER", " CF-Connecting-IP ")
    assert Settings.from_env().client_ip_header == "cf-connecting-ip"
    monkeypatch.delenv("CLIENT_IP_HEADER")
    assert Settings.from_env().client_ip_header is None
