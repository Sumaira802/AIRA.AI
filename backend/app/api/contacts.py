from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import database

router = APIRouter(prefix="/contacts", tags=["contacts"])


class ContactIn(BaseModel):
    name: str
    phone: str


@router.get("")
def list_contacts():
    return database.list_contacts()


@router.post("")
def add_contact(data: ContactIn):
    name = data.name.strip()
    digits = "".join(c for c in data.phone if c.isdigit())
    if len(name) < 2:
        raise HTTPException(400, "Name must be at least 2 characters")
    if len(digits) < 10:
        raise HTTPException(400, "Enter the full phone number with country code, e.g. +92 300 1234567")
    return database.add_contact(name, data.phone.strip())


@router.delete("/{contact_id}")
def delete_contact(contact_id: int):
    database.delete_contact(contact_id)
    return {"ok": True}
