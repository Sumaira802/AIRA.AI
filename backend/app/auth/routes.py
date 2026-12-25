import sqlite3

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from ..database import get_conn
from ..state import state
from ..voice.service import voice
from .security import hash_password, verify_password

router = APIRouter(prefix="/auth", tags=["auth"])


class SignupIn(BaseModel):
    name: str
    email: str
    password: str


class LoginIn(BaseModel):
    email: str
    password: str


@router.post("/signup")
def signup(data: SignupIn):
    name = data.name.strip()
    email = data.email.strip().lower()

    if len(name) < 2:
        raise HTTPException(400, "Name must be at least 2 characters")
    if "@" not in email or "." not in email:
        raise HTTPException(400, "Please enter a valid email")
    if len(data.password) < 6:
        raise HTTPException(400, "Password must be at least 6 characters")

    try:
        with get_conn() as conn:
            cur = conn.execute(
                "INSERT INTO users (name, email, password_hash) VALUES (?, ?, ?)",
                (name, email, hash_password(data.password)),
            )
            user_id = cur.lastrowid
    except sqlite3.IntegrityError:
        raise HTTPException(400, "Email already in use")

    state.user_name = name
    return {"id": user_id, "name": name, "email": email}


@router.post("/login")
def login(data: LoginIn):
    email = data.email.strip().lower()
    with get_conn() as conn:
        row = conn.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()

    if row is None or not verify_password(data.password, row["password_hash"]):
        raise HTTPException(401, "Invalid email and password")

    state.user_name = row["name"]
    return {"id": row["id"], "name": row["name"], "email": row["email"]}


@router.post("/logout")
def logout():
    voice.stop_listening()
    return {"ok": True}