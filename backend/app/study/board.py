"""The whiteboard shared with the screen: what the teacher has written so far."""
from ..ws.manager import hub

BOARD = {"title": "", "language": "", "steps": [], "running": False}
LOG: list[dict] = []          # progress lines of the assignment helper (kept so the screen can reload them)
LAST_OUTPUTS: set[str] = set()   # files AIRA created (only these may be opened from the screen)


def emit_board(op: str, **data):
    hub.emit({"type": "board", "op": op, **data})


def emit_study(stage: str, detail: str = "", **data):
    LOG.append({"stage": stage, "detail": detail})
    del LOG[:-60]
    hub.emit({"type": "study", "stage": stage, "detail": detail, **data})
