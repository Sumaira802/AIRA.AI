from typing import Any

from fastapi import APIRouter, Body

from .. import database
from ..voice.service import voice

router = APIRouter(prefix="/settings", tags=["settings"])


@router.get("")
def get_settings():
    return database.get_settings()


@router.put("")
def put_settings(payload: dict[str, Any] = Body(...)):
    before = database.get_settings()
    after = database.set_settings(payload)
    if before["language"] != after["language"] or before["whisper_model"] != after["whisper_model"]:
        if after["voice_engine"] != "windows":
            voice.preload()      # load the newly selected model in the background
    if before["voice_engine"] != after["voice_engine"] or before["mic_device"] != after["mic_device"]:
        import threading

        if after["voice_engine"] != "windows":
            voice.preload()
        threading.Thread(target=voice.restart_if_listening, daemon=True).start()
    return after
