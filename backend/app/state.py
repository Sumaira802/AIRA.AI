import time


class AppState:
    def __init__(self):
        self.listening = False
        self.speaking = False
        self.speaking_since = 0.0
        self.speaking_ended = 0.0
        self.user_name = ""       # the name entered at sign-up; written on assignments
        self.last_contact = None   # "him / her" in a later command means this person
        self.busy = False
        self._pending = None     # confirmation / waiting-for-message state (expires after 60 seconds)
        self._pending_at = 0.0
        self.dictation = None    # active "save as .docx" dictation session
        self.typing = False      # live typing mode: everything spoken is typed into the active window
        self._context = None     # ("whatsapp", timestamp): lets "search Ali" mean a WhatsApp chat search

    @property
    def pending(self):
        if self._pending is not None and time.time() - self._pending_at > 60:
            self._pending = None
        return self._pending

    @pending.setter
    def pending(self, value):
        self._pending = value
        self._pending_at = time.time()

    def set_context(self, name: str | None):
        self._context = (name, time.time()) if name else None

    def context(self) -> str | None:
        if self._context and time.time() - self._context[1] < 600:   # remembered for 10 minutes
            return self._context[0]
        return None


state = AppState()


def snapshot() -> dict:
    return {
        "type": "state",
        "listening": state.listening,
        "speaking": state.speaking,
        "busy": state.busy,
        "dictating": state.dictation is not None,
        "typing": state.typing,
    }
