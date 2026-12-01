from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import ValidationError

from ..config import Settings
from ..deps import get_current_user, get_habit_or_404, get_settings, get_store, resolve_today
from ..models import Habit, HabitCreate, HabitOut, HabitStats, HabitUpdate, User
from ..stats import compute_stats
from ..storage import Store

router = APIRouter(tags=["habits"])


@router.get("/habits", response_model=list[HabitOut])
def list_habits(
    include_archived: bool = False,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
):
    return store.list_habits(user.id, include_archived=include_archived)


@router.post("/habits", response_model=HabitOut, status_code=status.HTTP_201_CREATED)
def create_habit(
    body: HabitCreate,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
):
    return store.save_habit(Habit(**body.model_dump(), user_id=user.id))


@router.get("/habits/{habit_id}", response_model=HabitOut)
def get_habit(habit: Habit = Depends(get_habit_or_404)):
    return habit


@router.patch("/habits/{habit_id}", response_model=HabitOut)
def update_habit(
    body: HabitUpdate,
    habit: Habit = Depends(get_habit_or_404),
    store: Store = Depends(get_store),
):
    # exclude_unset: solo los campos que vienen en el JSON (permite poner emoji a null)
    changes = body.model_dump(exclude_unset=True)
    try:
        updated = Habit.model_validate(habit.model_dump() | changes)
    except ValidationError as e:
        raise HTTPException(status_code=422, detail=e.errors(include_context=False)) from e
    return store.save_habit(updated)


@router.post("/habits/{habit_id}/archive", response_model=HabitOut)
def archive_habit(habit: Habit = Depends(get_habit_or_404), store: Store = Depends(get_store)):
    return store.save_habit(habit.model_copy(update={"archived": True}))


@router.post("/habits/{habit_id}/unarchive", response_model=HabitOut)
def unarchive_habit(habit: Habit = Depends(get_habit_or_404), store: Store = Depends(get_store)):
    return store.save_habit(habit.model_copy(update={"archived": False}))


@router.delete("/habits/{habit_id}", status_code=status.HTTP_204_NO_CONTENT)
def delete_habit(habit: Habit = Depends(get_habit_or_404), store: Store = Depends(get_store)):
    store.delete_habit(habit.user_id, habit.id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/habits/{habit_id}/stats", response_model=HabitStats)
def habit_stats(
    today: date | None = None,
    habit: Habit = Depends(get_habit_or_404),
    store: Store = Depends(get_store),
    settings: Settings = Depends(get_settings),
):
    checks = store.list_checks(habit.user_id, habit_id=habit.id)
    return compute_stats(habit, checks, resolve_today(today, settings), settings.timezone)


@router.get("/stats", response_model=list[HabitStats])
def all_stats(
    today: date | None = None,
    user: User = Depends(get_current_user),
    store: Store = Depends(get_store),
    settings: Settings = Depends(get_settings),
):
    """Estadísticas de todos los hábitos activos en una sola llamada."""
    day = resolve_today(today, settings)
    all_checks = store.list_checks(user.id)
    return [
        compute_stats(h, [c for c in all_checks if c.habit_id == h.id], day, settings.timezone)
        for h in store.list_habits(user.id)
    ]
