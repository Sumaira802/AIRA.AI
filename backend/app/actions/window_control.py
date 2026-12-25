"""AIRA's own window must never get in the way of what it controls.
'ghost' makes it invisible and click-through for a moment (the Flutter app does the work)."""
import time
from contextlib import contextmanager

from ..ws.manager import hub


@contextmanager
def ghost(delay: float = 0.22):
    hub.emit({"type": "window", "action": "ghost"})
    time.sleep(delay)
    try:
        yield
    finally:
        hub.emit({"type": "window", "action": "solid"})
