from datetime import date

from fastapi import APIRouter, Depends, HTTPException
from pydantic import BaseModel

from ..deps import get_habit_or_404, get_store
from ..models import Check, Habit
from ..storage import JsonStore

router = APIRouter(tags=["checks"])


class CheckBody(BaseModel):
    done: bool


@router.get("/checks", response_model=list[Check])
def list_checks(
    start: date | None = None,
    end: date | None = None,
    habit_id: str | None = None,
    store: JsonStore = Depends(get_store),
):
    if start and end and start > end:
        raise HTTPException(status_code=422, detail="start no puede ser posterior a end")
    return store.list_checks(habit_id=habit_id, start=start, end=end)


@router.put("/checks/{habit_id}/{day}", response_model=Check)
def set_check(
    day: date,
    body: CheckBody,
    habit: Habit = Depends(get_habit_or_404),
    store: JsonStore = Depends(get_store),
):
    """Marca (done=true) o desmarca (done=false) un día, también días pasados."""
    return store.set_check(Check(habit_id=habit.id, date=day, done=body.done))
