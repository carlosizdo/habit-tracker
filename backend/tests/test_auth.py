"""Registro, login, tokens y aislamiento entre usuarios (con JSON y Postgres)."""

from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient

from app.config import Settings
from app.main import create_app
from app.security import create_access_token, hash_password, verify_password

SECRET = "secreto-de-test-con-al-menos-32-bytes-de-largo"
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
    token, _ = create_access_token(
        user_id, "otro-secreto-distinto-tambien-de-32-bytes-o-mas", timedelta(days=1)
    )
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


# ---------- demo ----------


def test_demo_creates_temporary_user_with_six_weeks_of_data(client):
    r = client.post("/auth/demo")
    assert r.status_code == 201
    assert r.json()["user"]["is_demo"] is True
    auth = bearer(r)

    habits = client.get("/habits", headers=auth).json()
    assert len(habits) == 4
    checks = client.get("/checks", headers=auth).json()
    dates = sorted(c["date"] for c in checks)
    span = (date.fromisoformat(dates[-1]) - date.fromisoformat(dates[0])).days
    assert span >= 35  # ~6 semanas de historial

    stats = client.get("/stats", headers=auth).json()
    assert any(s["current_streak"] >= 5 for s in stats)  # hay rachas visibles


def test_each_demo_is_isolated(client):
    first = bearer(client.post("/auth/demo"))
    second = bearer(client.post("/auth/demo"))
    habit_id = client.get("/habits", headers=first).json()[0]["id"]

    client.delete(f"/habits/{habit_id}", headers=second)  # no es suyo: 404
    assert len(client.get("/habits", headers=first).json()) == 4


def test_cannot_log_in_as_demo_user_with_a_password(client):
    email = client.post("/auth/demo").json()["user"]["email"]
    r = client.post("/auth/login", json={"email": email, "password": "cualquier-cosa"})
    assert r.status_code == 401


def test_old_demo_users_are_deleted_when_a_new_demo_starts(tmp_path, store):
    settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, demo_hours=0)
    with TestClient(create_app(settings, store=store)) as c:
        old = c.post("/auth/demo").json()["user"]["id"]
        c.post("/auth/demo")  # con demo_hours=0, la anterior ya ha caducado
        assert store.get_user(old) is None


def test_demo_weekly_habit_has_a_streak(client):
    auth = bearer(client.post("/auth/demo"))
    stats = client.get("/stats", headers=auth).json()
    weekly = [s for s in stats if s["streak_unit"] == "weeks"]
    assert weekly and weekly[0]["current_streak"] >= 3


def test_global_limit_of_active_demos(tmp_path, store):
    settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, max_active_demos=2)
    with TestClient(create_app(settings, store=store)) as c:
        assert c.post("/auth/demo").status_code == 201
        assert c.post("/auth/demo").status_code == 201
        r = c.post("/auth/demo")
        assert r.status_code == 503
        assert r.headers["Retry-After"] == "3600"
        # Crear una cuenta normal sigue funcionando
        assert register(c, "real@ejemplo.com").status_code == 201
        assert store.count_demo_users() == 2


def test_max_active_demos_from_env(monkeypatch):
    monkeypatch.setenv("JWT_SECRET", SECRET)
    monkeypatch.setenv("MAX_ACTIVE_DEMOS", "50")
    assert Settings.from_env().max_active_demos == 50


# ---------- borrar cuenta (RGPD) ----------


def delete_account(client, headers, password=PASSWORD):
    body = None if password is None else {"password": password}
    return client.request("DELETE", "/auth/me", json=body, headers=headers)


def test_delete_account_with_password(client, two_users):
    ana, bob, _ = two_users
    assert delete_account(client, ana).status_code == 204
    # El token de Ana deja de valer y su email queda libre
    assert client.get("/auth/me", headers=ana).status_code == 401
    assert register(client, "ana@ejemplo.com").status_code == 201
    # Bob no se entera
    assert client.get("/auth/me", headers=bob).status_code == 200


@pytest.mark.parametrize("password", ["incorrecta", "", None])
def test_delete_account_needs_the_right_password(client, two_users, password):
    ana, _, habit_id = two_users
    r = delete_account(client, ana, password)
    # 403 y no 401: la sesión sigue siendo válida y el frontend no la cierra
    assert r.status_code == 403
    assert client.get(f"/habits/{habit_id}", headers=ana).status_code == 200


def test_delete_account_wrong_passwords_are_rate_limited(tmp_path, store):
    settings = Settings(jwt_secret=SECRET, data_dir=tmp_path, auth_failures_per_minute=2)
    with TestClient(create_app(settings, store=store)) as client:
        ana = bearer(register(client))
        assert delete_account(client, ana, "mal").status_code == 403
        assert delete_account(client, ana, "mal").status_code == 403
        assert delete_account(client, ana).status_code == 429


def test_delete_demo_account_without_password(client):
    demo = bearer(client.post("/auth/demo"))
    assert delete_account(client, demo, password=None).status_code == 204
    assert client.get("/auth/me", headers=demo).status_code == 401


def test_delete_account_requires_a_session(client):
    assert client.request("DELETE", "/auth/me", json={"password": PASSWORD}).status_code == 401


# ---------- exportar datos (RGPD) ----------


def test_export_contains_all_my_data_and_nothing_else(client, two_users):
    ana, bob, habit_id = two_users
    archived = client.post("/habits", json={"name": "Viejo"}, headers=ana).json()
    client.post(f"/habits/{archived['id']}/archive", headers=ana)

    r = client.get("/auth/me/export", headers=ana)
    assert r.status_code == 200
    assert r.headers["content-disposition"].startswith('attachment; filename="habitos-')
    data = r.json()
    assert data["format_version"] == 1
    assert data["user"]["email"] == "ana@ejemplo.com"
    assert "password_hash" not in r.text
    # También los archivados; ningún dato interno ni de otros usuarios
    assert {h["name"] for h in data["habits"]} == {"De Ana", "Viejo"}
    assert all("user_id" not in h for h in data["habits"])
    assert data["checks"] == [{"habit_id": habit_id, "date": DAY, "done": True}]

    bob_data = client.get("/auth/me/export", headers=bob).json()
    assert bob_data["habits"] == [] and bob_data["checks"] == []


def test_export_requires_a_session(client):
    assert client.get("/auth/me/export").status_code == 401


# ---------- cambiar contraseña y cerrar sesión en todos los dispositivos ----------

NEW_PASSWORD = "otra-contraseña-larga"


def change_password(client, headers, current=PASSWORD, new=NEW_PASSWORD):
    return client.post(
        "/auth/password",
        json={"current_password": current, "new_password": new},
        headers=headers,
    )


def login(client, email="ana@ejemplo.com", password=PASSWORD):
    return client.post("/auth/login", json={"email": email, "password": password})


def test_change_password_revokes_other_sessions(client):
    phone = bearer(register(client))
    laptop = bearer(login(client))

    r = change_password(client, phone)
    assert r.status_code == 200
    phone_new = bearer(r)

    # Los tokens viejos (de este y de otros dispositivos) ya no valen; el nuevo sí
    assert client.get("/auth/me", headers=phone).status_code == 401
    assert client.get("/auth/me", headers=laptop).status_code == 401
    assert client.get("/auth/me", headers=phone_new).status_code == 200
    # Solo sirve la contraseña nueva
    assert login(client).status_code == 401
    assert login(client, password=NEW_PASSWORD).status_code == 200


def test_change_password_needs_the_current_one(client):
    headers = bearer(register(client))
    r = change_password(client, headers, current="incorrecta")
    assert r.status_code == 403
    # Nada cambia y la sesión sigue viva
    assert client.get("/auth/me", headers=headers).status_code == 200
    assert login(client).status_code == 200


def test_change_password_validates_the_new_one(client):
    headers = bearer(register(client))
    assert change_password(client, headers, new="corta").status_code == 422


def test_demo_cannot_change_password(client):
    demo = bearer(client.post("/auth/demo"))
    r = change_password(client, demo, current="", new=NEW_PASSWORD)
    assert r.status_code == 403
    assert r.json()["detail"] == "Las cuentas demo no tienen contraseña"


def test_logout_all_revokes_every_session(client, two_users):
    ana, bob, _ = two_users
    ana_laptop = bearer(login(client))

    assert client.post("/auth/logout-all", headers=ana).status_code == 204
    assert client.get("/auth/me", headers=ana).status_code == 401
    assert client.get("/auth/me", headers=ana_laptop).status_code == 401
    assert client.get("/auth/me", headers=bob).status_code == 200  # Bob sigue dentro
    # Puede volver a entrar con su contraseña
    assert client.get("/auth/me", headers=bearer(login(client))).status_code == 200


def test_tokens_without_version_still_work(client):
    """Los tokens emitidos antes de token_version no llevan `ver`: valen como 0."""
    import jwt

    from app.security import ALGORITHM

    user_id = register(client).json()["user"]["id"]
    exp = datetime.now(UTC) + timedelta(days=1)
    old = jwt.encode({"sub": user_id, "exp": exp}, SECRET, algorithm=ALGORITHM)
    headers = {"Authorization": f"Bearer {old}"}
    assert client.get("/auth/me", headers=headers).status_code == 200

    client.post("/auth/logout-all", headers=headers)
    assert client.get("/auth/me", headers=headers).status_code == 401


# ---------- importar datos (modo sin cuenta o JSON exportado) ----------


def local_data(*names, checks_per_habit=2):
    """Lo que manda el frontend desde el modo sin cuenta (ids inventados)."""
    habits = [
        {"id": f"local-{i}", "name": n, "created_at": "2026-11-01T10:00:00Z"}
        for i, n in enumerate(names)
    ]
    checks = [
        {"habit_id": h["id"], "date": f"2026-11-{d + 20}", "done": True}
        for h in habits
        for d in range(checks_per_habit)
    ]
    return {"habits": habits, "checks": checks}


def test_import_adds_data_with_new_ids(client):
    ana = bearer(register(client))
    client.post("/habits", json={"name": "Ya estaba"}, headers=ana)

    r = client.post("/auth/me/import", json=local_data("Leer", "Correr"), headers=ana)
    assert r.status_code == 201
    body = r.json()
    assert (body["habits"], body["checks"]) == (2, 4)

    habits = client.get("/habits", headers=ana).json()
    assert {h["name"] for h in habits} == {"Ya estaba", "Leer", "Correr"}
    leer = next(h for h in habits if h["name"] == "Leer")
    assert not leer["id"].startswith("local-")  # id nuevo del servidor
    assert leer["created_at"].startswith("2026-11-01")  # se conserva la fecha
    checks = client.get("/checks", params={"habit_id": leer["id"]}, headers=ana).json()
    assert [c["date"] for c in checks] == ["2026-11-20", "2026-11-21"]
    # Devuelve la correspondencia de ids (para mover los recordatorios del móvil)
    assert body["ids"]["local-0"] == leer["id"]
    assert set(body["ids"]) == {"local-0", "local-1"}


def test_import_cannot_overwrite_another_users_habit(client, two_users):
    ana, bob, ana_habit = two_users
    data = local_data("Robado")
    data["habits"][0]["id"] = ana_habit  # Bob manda el id de un hábito de Ana
    data["checks"] = [{"habit_id": ana_habit, "date": DAY, "done": False}]

    assert client.post("/auth/me/import", json=data, headers=bob).status_code == 201
    # El de Ana sigue igual y Bob tiene su propia copia
    assert client.get(f"/habits/{ana_habit}", headers=ana).json()["name"] == "De Ana"
    assert client.get("/checks", headers=ana).json()[0]["done"] is True
    assert [h["name"] for h in client.get("/habits", headers=bob).json()] == ["Robado"]


def test_export_then_import_round_trip(client):
    ana = bearer(register(client, "ana@ejemplo.com"))
    client.post("/auth/me/import", json=local_data("Leer"), headers=ana)
    exported = client.get("/auth/me/export", headers=ana).json()

    bob = bearer(register(client, "bob@ejemplo.com"))
    assert client.post("/auth/me/import", json=exported, headers=bob).status_code == 201
    copy = client.get("/auth/me/export", headers=bob).json()
    assert [h["name"] for h in copy["habits"]] == ["Leer"]
    assert [(c["date"], c["done"]) for c in copy["checks"]] == [
        (c["date"], c["done"]) for c in exported["checks"]
    ]


@pytest.mark.parametrize(
    "change",
    [
        # check de un hábito que no viene
        lambda d: d["checks"].append({"habit_id": "otro", "date": DAY, "done": True}),
        # dos hábitos con el mismo id
        lambda d: d["habits"].append(dict(d["habits"][0])),
        # el mismo día dos veces
        lambda d: d["checks"].append(dict(d["checks"][0])),
        # datos de hábito no válidos
        lambda d: d["habits"][0].update(color="rojo"),
    ],
)
def test_import_rejects_inconsistent_data_without_saving_anything(client, change):
    ana = bearer(register(client))
    data = local_data("Leer")
    change(data)
    assert client.post("/auth/me/import", json=data, headers=ana).status_code == 422
    assert client.get("/habits", headers=ana).json() == []


def test_import_has_size_limits(client):
    ana = bearer(register(client))
    data = local_data(*[f"H{i}" for i in range(501)], checks_per_habit=0)
    assert client.post("/auth/me/import", json=data, headers=ana).status_code == 422


def test_import_requires_a_session(client):
    assert client.post("/auth/me/import", json=local_data("Leer")).status_code == 401
