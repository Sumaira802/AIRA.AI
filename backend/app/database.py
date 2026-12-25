import difflib
import sqlite3
import time
from datetime import datetime

from .config import BOOL_KEYS, CHOICES, DB_PATH, DEFAULT_SETTINGS


def _now() -> str:
    return datetime.now().isoformat(timespec="seconds")


def get_conn():
    conn = sqlite3.connect(DB_PATH, timeout=10)
    conn.row_factory = sqlite3.Row
    return conn


def init_db():
    with get_conn() as conn:
        conn.executescript(
            """
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL UNIQUE,
                password_hash TEXT NOT NULL,
                created_at TEXT DEFAULT CURRENT_TIMESTAMP
            );
            CREATE TABLE IF NOT EXISTS contacts (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                phone TEXT NOT NULL,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS activity_log (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                text TEXT NOT NULL,
                action TEXT,
                status TEXT,
                reply TEXT,
                source TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS chat_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                role TEXT NOT NULL,
                text TEXT NOT NULL,
                source TEXT,
                created_at TEXT
            );
            CREATE TABLE IF NOT EXISTS timetable (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                time TEXT NOT NULL,                    -- HH:MM, 24 hour, your laptop's local time
                title TEXT NOT NULL,
                description TEXT DEFAULT '',
                days TEXT DEFAULT '0,1,2,3,4,5,6',     -- Monday=0 ... Sunday=6
                on_date TEXT,                          -- one-time entry: YYYY-MM-DD
                enabled INTEGER DEFAULT 1,
                voice INTEGER DEFAULT 1,
                last_fired TEXT                        -- date it was last announced
            );
            CREATE TABLE IF NOT EXISTS documents_history (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                path TEXT NOT NULL,
                title TEXT DEFAULT '',
                kind TEXT DEFAULT 'generated',        -- generated | received | lesson | dictation
                language TEXT DEFAULT '',
                created_at TEXT NOT NULL
            );
            CREATE TABLE IF NOT EXISTS settings (
                key TEXT PRIMARY KEY,
                value TEXT NOT NULL
            );
            """
        )


# ---------------- settings ----------------
_settings_cache: dict = {"t": 0.0, "v": None}


def get_settings() -> dict:
    now = time.time()
    if _settings_cache["v"] is not None and now - _settings_cache["t"] < 2.0:
        return dict(_settings_cache["v"])
    with get_conn() as conn:
        rows = {r["key"]: r["value"] for r in conn.execute("SELECT key, value FROM settings")}
    out = {}
    for key, default in DEFAULT_SETTINGS.items():
        value = rows.get(key, default)
        out[key] = (value == "true") if key in BOOL_KEYS else value
    _settings_cache.update(t=now, v=out)
    return dict(out)


def get_setting(key: str):
    return get_settings()[key]


def set_settings(updates: dict) -> dict:
    with get_conn() as conn:
        for key, value in updates.items():
            if key not in DEFAULT_SETTINGS:
                continue
            if key in BOOL_KEYS:
                value = "true" if value in (True, "true", "True", 1) else "false"
            else:
                value = str(value).strip()
                if key in CHOICES and value not in CHOICES[key]:
                    continue
                if not value:
                    continue
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, value),
            )
    _settings_cache["v"] = None
    return get_settings()


# ---------------- chat ----------------
def add_chat(role: str, text: str, source: str):
    now = _now()
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO chat_messages (role, text, source, created_at) VALUES (?, ?, ?, ?)",
            (role, text, source, now),
        )
        return cur.lastrowid, now


def recent_chat(limit: int = 100) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute(
            "SELECT * FROM (SELECT * FROM chat_messages ORDER BY id DESC LIMIT ?) ORDER BY id ASC",
            (limit,),
        ).fetchall()
    return [
        {"id": r["id"], "role": r["role"], "text": r["text"], "source": r["source"], "time": r["created_at"]}
        for r in rows
    ]


def clear_chat():
    with get_conn() as conn:
        conn.execute("DELETE FROM chat_messages")


# ---------------- activity log ----------------
def add_log(text: str, action: str, status: str, reply: str, source: str):
    with get_conn() as conn:
        conn.execute(
            "INSERT INTO activity_log (text, action, status, reply, source, created_at) VALUES (?, ?, ?, ?, ?, ?)",
            (text, action, status, reply, source, _now()),
        )


def list_logs(limit: int = 200) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM activity_log ORDER BY id DESC LIMIT ?", (limit,)).fetchall()
    return [
        {
            "id": r["id"], "text": r["text"], "action": r["action"], "status": r["status"],
            "reply": r["reply"], "source": r["source"], "time": r["created_at"],
        }
        for r in rows
    ]


def clear_logs():
    with get_conn() as conn:
        conn.execute("DELETE FROM activity_log")


# ---------------- contacts ----------------
def list_contacts() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM contacts ORDER BY LOWER(name)").fetchall()
    return [{"id": r["id"], "name": r["name"], "phone": r["phone"]} for r in rows]


def add_contact(name: str, phone: str) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO contacts (name, phone, created_at) VALUES (?, ?, ?)", (name, phone, _now())
        )
        return {"id": cur.lastrowid, "name": name, "phone": phone}


def delete_contact(contact_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM contacts WHERE id = ?", (contact_id,))


def find_contact(name: str, fuzzy: bool = True, cutoff: float = 0.6) -> dict | None:
    n = name.strip().lower()
    if not n:
        return None
    contacts = list_contacts()
    for c in contacts:
        if c["name"].lower() == n:
            return c
    for c in contacts:
        cn = c["name"].lower()
        if len(n) >= 2 and (n in cn or cn in n):
            return c
    if not fuzzy:
        return None
    close = difflib.get_close_matches(n, [c["name"].lower() for c in contacts], n=1, cutoff=cutoff)
    if close:
        for c in contacts:
            if c["name"].lower() == close[0]:
                return c
    return None


# ---------------- timetable ----------------
def _tt_row(r) -> dict:
    return {
        "id": r["id"], "time": r["time"], "title": r["title"], "description": r["description"] or "",
        "days": [int(d) for d in (r["days"] or "").split(",") if d != ""], "on_date": r["on_date"],
        "enabled": bool(r["enabled"]), "voice": bool(r["voice"]), "last_fired": r["last_fired"],
    }


def list_timetable() -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM timetable ORDER BY time, id").fetchall()
    return [_tt_row(r) for r in rows]


def add_timetable(d: dict) -> dict:
    with get_conn() as conn:
        cur = conn.execute(
            "INSERT INTO timetable (time, title, description, days, on_date, enabled, voice) VALUES (?, ?, ?, ?, ?, ?, ?)",
            (d["time"], d["title"], d.get("description", ""), ",".join(str(x) for x in d.get("days", [])),
             d.get("on_date"), int(d.get("enabled", True)), int(d.get("voice", True))),
        )
        new_id = cur.lastrowid
    return get_timetable(new_id)


def get_timetable(entry_id: int) -> dict | None:
    with get_conn() as conn:
        r = conn.execute("SELECT * FROM timetable WHERE id = ?", (entry_id,)).fetchone()
    return _tt_row(r) if r else None


def update_timetable(entry_id: int, d: dict) -> dict | None:
    with get_conn() as conn:
        # changing the time or day makes the entry ready to be announced again
        conn.execute(
            "UPDATE timetable SET time=?, title=?, description=?, days=?, on_date=?, enabled=?, voice=?, last_fired=NULL WHERE id=?",
            (d["time"], d["title"], d.get("description", ""), ",".join(str(x) for x in d.get("days", [])),
             d.get("on_date"), int(d.get("enabled", True)), int(d.get("voice", True)), entry_id),
        )
    return get_timetable(entry_id)


def delete_timetable(entry_id: int):
    with get_conn() as conn:
        conn.execute("DELETE FROM timetable WHERE id = ?", (entry_id,))


def mark_timetable_fired(entry_id: int, day: str):
    with get_conn() as conn:
        conn.execute("UPDATE timetable SET last_fired = ? WHERE id = ?", (day, entry_id))


# ---------------- documents history (every document AIRA made or received) ----------------
def add_document_history(path: str, title: str = "", kind: str = "generated", language: str = "") -> None:
    """Remembers a document so it can be reopened later from the Documents tab. Never raises."""
    try:
        with get_conn() as conn:
            row = conn.execute("SELECT id FROM documents_history WHERE path = ? AND kind = ?", (str(path), kind)).fetchone()
            now = datetime.now().isoformat(timespec="seconds")
            if row:
                conn.execute("UPDATE documents_history SET created_at = ?, title = ?, language = ? WHERE id = ?",
                             (now, title, language, row["id"]))
            else:
                conn.execute("INSERT INTO documents_history (path, title, kind, language, created_at) VALUES (?, ?, ?, ?, ?)",
                             (str(path), title, kind, language, now))
    except Exception:
        pass


def list_document_history(limit: int = 200) -> list[dict]:
    with get_conn() as conn:
        rows = conn.execute("SELECT * FROM documents_history ORDER BY created_at DESC, id DESC LIMIT ?", (limit,)).fetchall()
    return [dict(r) for r in rows]


def get_document_history(item_id: int) -> dict | None:
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM documents_history WHERE id = ?", (item_id,)).fetchone()
    return dict(row) if row else None


def delete_document_history(item_id: int) -> None:
    with get_conn() as conn:
        conn.execute("DELETE FROM documents_history WHERE id = ?", (item_id,))
