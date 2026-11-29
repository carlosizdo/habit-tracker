import json
from datetime import date

from app.models import Check, Habit
from app.storage import JsonStore


def test_empty_store_returns_empty_lists(tmp_path):
    store = JsonStore(tmp_path)
    assert store.list_habits() == []
    assert store.list_checks() == []


def test_save_and_get_habit_persists_to_disk(tmp_path):
    store = JsonStore(tmp_path)
    habit = store.save_habit(Habit(name="Leer", emoji="📚"))

    # Una instancia nueva lee lo mismo desde disco
    other = JsonStore(tmp_path)
    assert other.get_habit(habit.id) == habit
    assert json.loads((tmp_path / "habits.json").read_text())[0]["name"] == "Leer"


def test_save_habit_updates_existing(tmp_path):
    store = JsonStore(tmp_path)
    habit = store.save_habit(Habit(name="Leer"))
    store.save_habit(habit.model_copy(update={"name": "Leer 20 min"}))

    habits = store.list_habits()
    assert len(habits) == 1
    assert habits[0].name == "Leer 20 min"


def test_archived_habits_hidden_by_default(tmp_path):
    store = JsonStore(tmp_path)
    store.save_habit(Habit(name="Activo"))
    store.save_habit(Habit(name="Archivado", archived=True))

    assert [h.name for h in store.list_habits()] == ["Activo"]
    assert len(store.list_habits(include_archived=True)) == 2


def test_set_check_replaces_same_day(tmp_path):
    store = JsonStore(tmp_path)
    day = date(2026, 11, 29)
    store.set_check(Check(habit_id="h1", date=day, done=True))
    store.set_check(Check(habit_id="h1", date=day, done=False))

    checks = store.list_checks(habit_id="h1")
    assert checks == [Check(habit_id="h1", date=day, done=False)]


def test_list_checks_filters_by_range(tmp_path):
    store = JsonStore(tmp_path)
    for d in (1, 10, 20):
        store.set_check(Check(habit_id="h1", date=date(2026, 11, d), done=True))

    result = store.list_checks(start=date(2026, 11, 5), end=date(2026, 11, 20))
    assert [c.date.day for c in result] == [10, 20]


def test_delete_habit_removes_its_checks(tmp_path):
    store = JsonStore(tmp_path)
    keep = store.save_habit(Habit(name="Keep"))
    gone = store.save_habit(Habit(name="Gone"))
    day = date(2026, 11, 29)
    store.set_check(Check(habit_id=keep.id, date=day, done=True))
    store.set_check(Check(habit_id=gone.id, date=day, done=True))

    assert store.delete_habit(gone.id) is True
    assert store.get_habit(gone.id) is None
    assert [c.habit_id for c in store.list_checks()] == [keep.id]
    assert store.delete_habit("no-existe") is False


def test_no_temp_files_left_behind(tmp_path):
    store = JsonStore(tmp_path)
    store.save_habit(Habit(name="Leer"))
    assert sorted(p.name for p in tmp_path.iterdir()) == ["habits.json"]
