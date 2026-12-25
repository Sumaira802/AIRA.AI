"""Daily timetable: speaks each entry at its time.
Runs inside the backend, so it works whenever AIRA is running - also when the laptop is locked (Win+L).
(It cannot run while the laptop is asleep or shut down.)"""
import re
import threading
import time
from datetime import datetime, timedelta

from . import database
from .voice import tts
from .ws.manager import hub

GRACE_MINUTES = 10          # a reminder that was missed by a few minutes (busy / just woke up) is still announced
CHECK_EVERY = 10            # seconds


def clock12(hhmm: str) -> str:
    h, m = (int(x) for x in hhmm.split(":"))
    return f"{(h % 12) or 12}:{m:02d} {'AM' if h < 12 else 'PM'}"


def applies(entry: dict, day: datetime) -> bool:
    if entry["on_date"]:
        return entry["on_date"] == day.date().isoformat()
    return day.weekday() in entry["days"]


def _scheduled(entry: dict, day: datetime) -> datetime:
    h, m = (int(x) for x in entry["time"].split(":"))
    return day.replace(hour=h, minute=m, second=0, microsecond=0)


def todays_entries(now: datetime | None = None) -> list[dict]:
    now = now or datetime.now()
    return [e for e in database.list_timetable() if e["enabled"] and applies(e, now)]


def next_entry(now: datetime | None = None) -> dict | None:
    now = now or datetime.now()
    today = now.date().isoformat()
    for e in todays_entries(now):                      # already sorted by time
        if _scheduled(e, now) > now and e["last_fired"] != today:
            return e
    return None


def speech_for(entry: dict, late: bool) -> str:
    t = clock12(entry["time"])
    title = entry["title"].strip()
    phrase = title if re.search(r"\btime\b", title, re.I) else f"{title} time"
    prefix = f"Missed reminder from {t}. " if late else ""
    text = f"{prefix}It's {t}, {phrase}."
    if entry["description"].strip():
        text += " " + entry["description"].strip()
    return text


def fire(entry: dict, late: bool = False) -> None:
    text = speech_for(entry, late)
    if entry["voice"]:
        tts.speak(text, limit=420)
    hub.emit({"type": "reminder", "id": entry["id"], "time": entry["time"], "time12": clock12(entry["time"]),
              "title": entry["title"], "description": entry["description"], "late": late})
    database.add_log(f"Timetable: {entry['title']}", "reminder", "ok", text, "timetable")


def check_once(now: datetime | None = None) -> list[dict]:
    """Announces every entry whose time has come. Returns the entries that were announced."""
    now = now or datetime.now()
    today = now.date().isoformat()
    fired = []
    for e in database.list_timetable():
        if not e["enabled"] or not applies(e, now) or e["last_fired"] == today:
            continue
        due = _scheduled(e, now)
        if due <= now <= due + timedelta(minutes=GRACE_MINUTES):
            database.mark_timetable_fired(e["id"], today)      # first, so it is never announced twice
            fire(e, late=(now - due) > timedelta(minutes=3))
            fired.append(e)
    return fired


def _loop():
    while True:
        try:
            check_once()
        except Exception:
            pass
        time.sleep(CHECK_EVERY)


def start() -> None:
    threading.Thread(target=_loop, daemon=True).start()