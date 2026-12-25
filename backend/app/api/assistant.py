from fastapi import APIRouter
from pydantic import BaseModel

from .. import database
from ..brain import intent_router
from ..voice.service import voice
from ..ws.manager import hub
from ..state import state

router = APIRouter()


class CommandIn(BaseModel):
    text: str


@router.post("/command")
def command(data: CommandIn):
    return intent_router.handle(data.text, "text")


@router.post("/voice/toggle")
def voice_toggle():
    ok, message = voice.toggle()
    return {"listening": state.listening, "message": message}


@router.post("/voice/start")
def voice_start():
    ok, message = voice.start_listening()
    return {"listening": state.listening, "message": message}


@router.post("/voice/stop")
def voice_stop():
    voice.stop_listening()
    return {"listening": state.listening, "message": None}


@router.get("/voice/status")
def voice_status():
    return {"listening": state.listening, "model": hub.model}


@router.get("/chat/history")
def chat_history(limit: int = 100):
    return database.recent_chat(limit)


@router.delete("/chat")
def chat_clear():
    database.clear_chat()
    return {"ok": True}


@router.get("/logs")
def logs(limit: int = 200):
    return database.list_logs(limit)


@router.delete("/logs")
def logs_clear():
    database.clear_logs()
    return {"ok": True}
