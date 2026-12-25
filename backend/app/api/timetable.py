import re
from datetime import date

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import database, scheduler

router = APIRouter(prefix="/timetable", tags=["timetable"])


class EntryIn(BaseModel):
    time: str                              # "HH:MM", 24 hour
    title: str
    description: str = ""
    days: list[int] = [0, 1, 2, 3, 4, 5, 6]
    on_date: str | None = None             # "YYYY-MM-DD" for a one-time entry
    enabled: bool = True
    voice: bool = True


def _clean(data: EntryIn) -> dict:
    if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", data.time):
        raise HTTPException(400, "Wrong time. Use e.g. 05:30 PM or 17:30.")
    title = data.title.strip()
    if not title:
        raise HTTPException(400, "Please write what you will do.")
    if data.on_date:
        try:
            date.fromisoformat(data.on_date)
        except ValueError:
            raise HTTPException(400, "Date must look like 2026-11-25.")
    days = sorted({d for d in data.days if 0 <= d <= 6})
    if not data.on_date and not days:
        raise HTTPException(400, "Choose at least one day.")
    return {
        "time": data.time,
        "title": title[:80],
        "description": data.description.strip()[:300],
        "days": days,
        "on_date": data.on_date,
        "enabled": data.enabled,
        "voice": data.voice,
    }


def _check_conflict(entry: dict, ignore_id: int | None = None) -> None:
    existing = database.list_timetable()
    entry_date = entry.get("on_date")
    entry_days = set(entry.get("days") or [])
    for item in existing:
        if ignore_id is not None and item.get("id") == ignore_id:
            continue
        if item.get("time") != entry["time"]:
            continue
        item_date = item.get("on_date")
        item_days = set(item.get("days") or [])
        if entry_date and item_date:
            if entry_date == item_date:
                raise HTTPException(400, "This time and date is already saved.")
        elif entry_date and not item_date:
            d = date.fromisoformat(entry_date)
            if d.weekday() in item_days:
                raise HTTPException(400, "This time and date is already saved.")
        elif not entry_date and item_date:
            d = date.fromisoformat(item_date)
            if d.weekday() in entry_days:
                raise HTTPException(400, "This time and date is already saved.")
        else:
            if entry_days.intersection(item_days):
                raise HTTPException(400, "This time and date is already saved.")


@router.get("")
def list_entries():
    return database.list_timetable()


@router.post("")
def create(data: EntryIn):
    cleaned = _clean(data)
    _check_conflict(cleaned)
    return database.add_timetable(cleaned)


@router.put("/{entry_id}")
def update(entry_id: int, data: EntryIn):
    if database.get_timetable(entry_id) is None:
        raise HTTPException(404, "Entry not found")
    cleaned = _clean(data)
    _check_conflict(cleaned, ignore_id=entry_id)
    return database.update_timetable(entry_id, cleaned)


@router.delete("/{entry_id}")
def delete(entry_id: int):
    database.delete_timetable(entry_id)
    return {"ok": True}


@router.post("/{entry_id}/test")
def test_voice(entry_id: int):
    entry = database.get_timetable(entry_id)
    if entry is None:
        raise HTTPException(404, "Entry not found")
    scheduler.fire({**entry, "voice": True}, late=False)       # speaks it now so you can hear how it sounds
    return {"ok": True}