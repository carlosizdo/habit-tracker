"""Tests del almacenamiento. Los que usan `store` corren con JSON y Postgres."""

import json
from datetime import UTC, date, datetime, timedelta

import pytest

from app.models import Check, Frequency, Habit, User
from app.storage import JsonStore
from app.storage.base import EmailAlreadyRegistered

DAY = date(2026, 11, 29)


# ---------- usuarios ----------


def test_create_and_get_user(store):
    user = store.create_user(User(email="Ana@Ejemplo.com", password_hash="h"))
    assert user.email == "ana@ejemplo.com"  # siempre en minúsculas
    assert store.get_user(user.id) == user
    assert store.get_user_by_email("ANA@ejemplo.com") == user
    assert store.get_user("no-existe") is None
    assert store.get_user_by_email("nadie@ejemplo.com") is None


def test_duplicate_email_is_rejected(store):
    store.create_user(User(email="ana@ejemplo.com", password_hash="h"))
    with pytest.raises(EmailAlreadyRegistered):
        store.create_user(User(email="ANA@ejemplo.com", password_hash="h"))


def test_delete_old_demo_users_with_their_data(store, make_user):
    now = datetime.now(UTC)
    real = make_user("real@ejemplo.com")
    old_demo = make_user("demo-1@demo.invalid", is_demo=True, created_at=now - timedelta(days=2))
    new_demo = make_user("demo-2@demo.invalid", is_demo=True)
    habit = store.save_habit(Habit(name="Demo", user_id=old_demo.id))
    store.set_check(Check(habit_id=habit.id, date=DAY, done=True))

    assert store.delete_demo_users_created_before(now - timedelta(days=1)) == 1
    assert store.get_user(old_demo.id) is None
    assert store.get_user(new_demo.id) is not None
    assert store.get_user(real.id) is not None
    assert store.list_checks(old_demo.id) == []


def test_claim_orphan_habits(store, make_user):
    user = make_user()
    store.save_habit(Habit(name="De antes", user_id=None))
    assert store.list_habits(user.id) == []

    assert store.claim_orphan_habits(user.id) == 1
    assert [h.name for h in store.list_habits(user.id)] == ["De antes"]
    assert store.claim_orphan_habits(user.id) == 0


# ---------- hábitos ----------


def test_empty_store_returns_empty_lists(store, make_user):
    user = make_user()
    assert store.list_habits(user.id) == []
    assert store.list_checks(user.id) == []


def test_save_and_get_habit(store, make_user):
    user = make_user()
    habit = store.save_habit(
        Habit(
            name="Gym",
            emoji="💪",
            frequency=Frequency(type="weekly", times_per_week=3),
            user_id=user.id,
        )
    )
    assert store.get_habit(user.id, habit.id) == habit
    assert store.get_habit(user.id, "no-existe") is None


def test_save_habit_updates_existing(store, make_user):
    user = make_user()
    habit = store.save_habit(Habit(name="Leer", user_id=user.id))
    store.save_habit(habit.model_copy(update={"name": "Leer 20 min", "emoji": None}))

    habits = store.list_habits(user.id)
    assert len(habits) == 1
    assert habits[0].name == "Leer 20 min"
    assert habits[0].created_at == habit.created_at


def test_archived_habits_hidden_by_default(store, make_user):
    user = make_user()
    store.save_habit(Habit(name="Activo", user_id=user.id))
    store.save_habit(Habit(name="Archivado", archived=True, user_id=user.id))

    assert [h.name for h in store.list_habits(user.id)] == ["Activo"]
    assert len(store.list_habits(user.id, include_archived=True)) == 2


def test_set_check_replaces_same_day(store, make_user):
    user = make_user()
    habit = store.save_habit(Habit(name="Leer", user_id=user.id))
    store.set_check(Check(habit_id=habit.id, date=DAY, done=True))
    store.set_check(Check(habit_id=habit.id, date=DAY, done=False))

    assert store.list_checks(user.id, habit_id=habit.id) == [
        Check(habit_id=habit.id, date=DAY, done=False)
    ]


def test_list_checks_filters_by_range(store, make_user):
    user = make_user()
    habit = store.save_habit(Habit(name="Leer", user_id=user.id))
    for d in (1, 10, 20):
        store.set_check(Check(habit_id=habit.id, date=date(2026, 11, d), done=True))

    result = store.list_checks(user.id, start=date(2026, 11, 5), end=date(2026, 11, 20))
    assert [c.date.day for c in result] == [10, 20]


def test_delete_habit_removes_its_checks(store, make_user):
    user = make_user()
    keep = store.save_habit(Habit(name="Keep", user_id=user.id))
    gone = store.save_habit(Habit(name="Gone", user_id=user.id))
    store.set_check(Check(habit_id=keep.id, date=DAY, done=True))
    store.set_check(Check(habit_id=gone.id, date=DAY, done=True))

    assert store.delete_habit(user.id, gone.id) is True
    assert store.get_habit(user.id, gone.id) is None
    assert [c.habit_id for c in store.list_checks(user.id)] == [keep.id]
    assert store.delete_habit(user.id, "no-existe") is False


# ---------- aislamiento entre usuarios ----------


def test_users_only_see_their_own_data(store, make_user):
    ana, bob = make_user("ana@ejemplo.com"), make_user("bob@ejemplo.com")
    habit = store.save_habit(Habit(name="De Ana", user_id=ana.id))
    store.set_check(Check(habit_id=habit.id, date=DAY, done=True))

    assert store.list_habits(bob.id, include_archived=True) == []
    assert store.get_habit(bob.id, habit.id) is None
    assert store.list_checks(bob.id) == []
    assert store.list_checks(bob.id, habit_id=habit.id) == []

    assert store.delete_habit(bob.id, habit.id) is False
    assert store.get_habit(ana.id, habit.id) is not None  # sigue ahí


# ---------- específicos de JSON ----------


def test_json_persists_to_disk(tmp_path):
    store = JsonStore(tmp_path)
    user = store.create_user(User(email="ana@ejemplo.com", password_hash="h"))
    habit = store.save_habit(Habit(name="Leer", emoji="📚", user_id=user.id))

    assert JsonStore(tmp_path).get_habit(user.id, habit.id) == habit
    assert json.loads((tmp_path / "habits.json").read_text())[0]["name"] == "Leer"


def test_json_no_temp_files_left_behind(tmp_path):
    JsonStore(tmp_path).save_habit(Habit(name="Leer"))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["habits.json"]


# ---------- comando claim-habits ----------


def test_manage_claim_habits(tmp_path, monkeypatch, capsys):
    from app.manage import main

    store = JsonStore(tmp_path)
    store.create_user(User(email="ana@ejemplo.com", password_hash="h"))
    store.save_habit(Habit(name="De antes"))
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    main(["claim-habits", "--email", "ANA@ejemplo.com"])

    assert "Asignados 1 hábitos" in capsys.readouterr().out
    user = store.get_user_by_email("ana@ejemplo.com")
    assert [h.name for h in store.list_habits(user.id)] == ["De antes"]


def test_manage_claim_habits_unknown_email(tmp_path, monkeypatch):
    from app.manage import main

    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(SystemExit):
        main(["claim-habits", "--email", "nadie@ejemplo.com"])


def test_count_demo_users(store, make_user):
    make_user("real@ejemplo.com")
    make_user("demo-1@demo.invalid", is_demo=True)
    make_user("demo-2@demo.invalid", is_demo=True)
    assert store.count_demo_users() == 2


def test_manage_purge_demos(tmp_path, monkeypatch, capsys):
    from app.manage import main

    store = JsonStore(tmp_path)
    old = store.create_user(
        User(
            email="demo-old@demo.invalid",
            password_hash="!",
            is_demo=True,
            created_at=datetime.now(UTC) - timedelta(hours=30),
        )
    )
    new = store.create_user(User(email="demo-new@demo.invalid", password_hash="!", is_demo=True))
    real = store.create_user(
        User(
            email="real@ejemplo.com",
            password_hash="h",
            created_at=datetime.now(UTC) - timedelta(days=90),
        )
    )
    monkeypatch.setenv("DATA_DIR", str(tmp_path))
    monkeypatch.delenv("DATABASE_URL", raising=False)

    main(["purge-demos"])

    assert "Borrados 1 usuarios demo" in capsys.readouterr().out
    assert store.get_user(old.id) is None
    assert store.get_user(new.id) is not None
    assert store.get_user(real.id) is not None  # las cuentas reales nunca se borran


def test_delete_user_removes_only_their_data(store, make_user):
    ana, bob = make_user("ana@ejemplo.com"), make_user("bob@ejemplo.com")
    for owner in (ana, bob):
        habit = store.save_habit(Habit(name="Leer", user_id=owner.id))
        store.set_check(Check(habit_id=habit.id, date=date(2026, 11, 25), done=True))

    assert store.delete_user(ana.id) is True
    assert store.get_user(ana.id) is None
    assert store.list_habits(ana.id, include_archived=True) == []
    assert store.list_checks(ana.id) == []
    # Bob no pierde nada
    assert len(store.list_habits(bob.id)) == 1
    assert len(store.list_checks(bob.id)) == 1
    # Borrar otra vez (o un id inventado) no falla
    assert store.delete_user(ana.id) is False


def test_revoke_sessions_bumps_version_and_can_change_password(store, make_user):
    ana, bob = make_user("ana@ejemplo.com"), make_user("bob@ejemplo.com")
    assert ana.token_version == 0

    assert store.revoke_sessions(ana.id) == 1
    assert store.get_user(ana.id).password_hash == "x"  # sin contraseña nueva, no cambia

    assert store.revoke_sessions(ana.id, new_password_hash="nuevo-hash") == 2
    ana = store.get_user(ana.id)
    assert (ana.token_version, ana.password_hash) == (2, "nuevo-hash")
    assert store.get_user(bob.id).token_version == 0  # a Bob no le afecta

    assert store.revoke_sessions("no-existe") is None


def test_import_data_adds_habits_and_checks(store, make_user):
    ana = make_user("ana@ejemplo.com")
    existing = store.save_habit(Habit(name="Ya estaba", user_id=ana.id))
    new = [Habit(name="Leer", user_id=ana.id), Habit(name="Correr", user_id=ana.id, archived=True)]
    checks = [Check(habit_id=new[0].id, date=DAY, done=True)]

    store.import_data(new, checks)

    names = {h.name for h in store.list_habits(ana.id, include_archived=True)}
    assert names == {"Ya estaba", "Leer", "Correr"}
    assert store.list_checks(ana.id) == checks
    assert store.get_habit(ana.id, existing.id) == existing
