"""Tests del almacenamiento. Los que usan `store` corren con JSON y Postgres."""

import json
from datetime import date

from app.models import Check, Frequency, Habit
from app.storage import JsonStore


def test_empty_store_returns_empty_lists(store):
    assert store.list_habits() == []
    assert store.list_checks() == []


def test_save_and_get_habit(store):
    habit = store.save_habit(
        Habit(name="Gym", emoji="💪", frequency=Frequency(type="weekly", times_per_week=3))
    )
    assert store.get_habit(habit.id) == habit
    assert store.get_habit("no-existe") is None


def test_save_habit_updates_existing(store):
    habit = store.save_habit(Habit(name="Leer"))
    store.save_habit(habit.model_copy(update={"name": "Leer 20 min", "emoji": None}))

    habits = store.list_habits()
    assert len(habits) == 1
    assert habits[0].name == "Leer 20 min"
    assert habits[0].created_at == habit.created_at


def test_archived_habits_hidden_by_default(store):
    store.save_habit(Habit(name="Activo"))
    store.save_habit(Habit(name="Archivado", archived=True))

    assert [h.name for h in store.list_habits()] == ["Activo"]
    assert len(store.list_habits(include_archived=True)) == 2


def test_set_check_replaces_same_day(store):
    habit = store.save_habit(Habit(name="Leer"))
    day = date(2026, 11, 29)
    store.set_check(Check(habit_id=habit.id, date=day, done=True))
    store.set_check(Check(habit_id=habit.id, date=day, done=False))

    assert store.list_checks(habit_id=habit.id) == [Check(habit_id=habit.id, date=day, done=False)]


def test_list_checks_filters_by_range(store):
    habit = store.save_habit(Habit(name="Leer"))
    for d in (1, 10, 20):
        store.set_check(Check(habit_id=habit.id, date=date(2026, 11, d), done=True))

    result = store.list_checks(start=date(2026, 11, 5), end=date(2026, 11, 20))
    assert [c.date.day for c in result] == [10, 20]


def test_delete_habit_removes_its_checks(store):
    keep = store.save_habit(Habit(name="Keep"))
    gone = store.save_habit(Habit(name="Gone"))
    day = date(2026, 11, 29)
    store.set_check(Check(habit_id=keep.id, date=day, done=True))
    store.set_check(Check(habit_id=gone.id, date=day, done=True))

    assert store.delete_habit(gone.id) is True
    assert store.get_habit(gone.id) is None
    assert [c.habit_id for c in store.list_checks()] == [keep.id]
    assert store.delete_habit("no-existe") is False


# ---------- específicos de JSON ----------


def test_json_persists_to_disk(tmp_path):
    habit = JsonStore(tmp_path).save_habit(Habit(name="Leer", emoji="📚"))

    assert JsonStore(tmp_path).get_habit(habit.id) == habit
    assert json.loads((tmp_path / "habits.json").read_text())[0]["name"] == "Leer"


def test_json_no_temp_files_left_behind(tmp_path):
    JsonStore(tmp_path).save_habit(Habit(name="Leer"))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["habits.json"]
