from pathlib import Path

from fastapi import APIRouter, HTTPException
from pydantic import BaseModel

from .. import languages as L
from ..actions import document
from ..brain import llm
from ..database import get_setting
from ..study import assignment, pickers, teacher
from ..study import board as B

router = APIRouter(prefix="/study", tags=["study"])


class ExplainIn(BaseModel):
    question: str
    language: str | None = None


class AgainIn(BaseModel):
    step: int = 1
    from_here: bool = False


class AttachIn(BaseModel):
    paths: list[str] = []


class AssignmentIn(BaseModel):
    paths: list[str] = []
    text: str = ""
    instruction: str = ""
    language: str | None = None
    live: bool = False
    topic: str = ""
    length: str = "medium"
    save_dir: str | None = None
    student: str = ""
    roll: str = ""
    teacher: str = ""
    university: str = ""
    course: str = ""


class OpenIn(BaseModel):
    path: str


@router.get("/status")
def status():
    ok, message = llm.status()
    if ok:
        llm.warm_async()                    # load the model now, so the first question is quick
    else:
        message = teacher.OLLAMA_RESTART_MSG
    return {
        "ready": ok,
        "message": message,
        "model": get_setting("ollama_model"),
        "downloads": str(Path.home() / "Downloads"),
    }


@router.post("/explain")
def explain(data: ExplainIn):
    key, question = L.detect(data.question)
    if teacher.is_gibberish_question(question):
        raise HTTPException(400, teacher.GIBBERISH_MSG)
    lang = data.language if data.language not in (None, "", "auto") else key
    if lang is None and get_setting("answer_language") != "auto":
        lang = get_setting("answer_language")
    ok, msg = teacher.start(question, lang)
    if not ok:
        raise HTTPException(400, msg)
    return {"ok": True}


@router.post("/again")
def again(data: AgainIn):
    ok, msg = teacher.again(data.step, data.from_here)
    if not ok:
        raise HTTPException(400, msg)
    return {"ok": True}


@router.post("/replay")
def replay():
    ok, msg = teacher.replay()
    if not ok:
        raise HTTPException(400, msg)
    return {"ok": True}


@router.post("/stop")
def stop():
    teacher.stop()
    assignment.stop()
    return {"ok": True}


@router.get("/models")
def models():
    return {"installed": llm.installed_models(), "current": get_setting("ollama_model")}


@router.get("/board")
def board():
    return {
        **B.BOARD,
        "log": B.LOG,
        "attachments": assignment.ATTACHMENTS,
        "assignment_running": assignment.is_running(),
        "lesson_running": teacher.is_running(),
    }


@router.post("/export")
def export():
    ok, msg = teacher.export_docx()
    if not ok:
        raise HTTPException(400, msg)
    return {"path": msg}


@router.post("/attachments")
def attachments(data: AttachIn):
    assignment.ATTACHMENTS[:] = data.paths
    return {"count": len(data.paths)}


@router.post("/assignment")
def make_assignment(data: AssignmentIn):
    paths = data.paths or list(assignment.ATTACHMENTS)
    opts = data.model_dump()
    if assignment.has_invalid_topic(paths, data.text, data.instruction, opts):
        raise HTTPException(400, teacher.GIBBERISH_MSG)
    ok, msg = assignment.start(paths, data.text, data.instruction, opts)
    if not ok:
        raise HTTPException(400, msg)
    return {"ok": True}


@router.post("/open")
def open_output(data: OpenIn):
    if data.path not in B.LAST_OUTPUTS or not Path(data.path).is_file():
        raise HTTPException(404, "File not found")
    document.open_path(Path(data.path))
    return {"ok": True}


@router.post("/pick-files")
def pick_files():
    try:
        return {"paths": pickers.pick_files()}
    except Exception as exc:
        raise HTTPException(400, f"I could not open the file window: {exc}")


@router.post("/pick-folder")
def pick_folder():
    try:
        return {"path": pickers.pick_folder()}
    except Exception as exc:
        raise HTTPException(400, f"I could not open the folder window: {exc}")


@router.get("/languages")
def languages():
    return {"recognition": L.RECOGNITION, "answer": L.ANSWER}