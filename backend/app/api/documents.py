from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from pathlib import Path

from .. import database
from ..actions import document
from ..config import DOCS_DIR

router = APIRouter(prefix="/documents", tags=["documents"])


class OpenIn(BaseModel):
    name: str


@router.get("")
def list_documents():
    return {"folder": str(DOCS_DIR), "files": document.list_documents()}


@router.post("/open")
def open_document(data: OpenIn):
    path = (DOCS_DIR / data.name).resolve()
    if DOCS_DIR.resolve() not in path.parents or not path.is_file():
        raise HTTPException(404, "File not found")
    document.open_path(path)
    return {"ok": True}


@router.get("/history")
def history():
    """Every document AIRA made or received (assignments, lessons, dictations, attachments), newest first."""
    out = []
    for row in database.list_document_history():
        p = Path(row["path"])
        out.append({**row, "name": p.name, "exists": p.is_file(), "size": p.stat().st_size if p.is_file() else 0})
    return out


@router.post("/history/{item_id}/open")
def open_history(item_id: int):
    row = database.get_document_history(item_id)
    path = Path(row["path"]) if row else None
    if not path or not path.is_file():
        raise HTTPException(404, "That file is not on the laptop any more.")
    document.open_path(path)                  # opens on the laptop (only files that are in the history can be opened)
    return {"ok": True}


@router.delete("/history/{item_id}")
def forget_history(item_id: int):
    database.delete_document_history(item_id)  # removes the entry only, the file itself is not deleted
    return {"ok": True}
