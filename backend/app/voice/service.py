import queue
import re
import threading
import time

from ..database import get_setting
from ..state import state
from ..ws.manager import emit_state, hub
from . import stt, tts
from .listener import Listener
from .winspeech import WinSpeech

MISSING_MSG = (
    "Whisper voice packages are not installed. In the backend terminal run: "
    "pip install -r requirements-voice.txt (then restart the server). The instant Windows voice works without them."
)

WAKE_RE = re.compile(
    r"^\W*(?:(?:hey|hi|hello|ok|okay)\W+)?(?:aira|ayra|aera|eira|aaira|ira|ayla)\b[\s,.:!?-]*", re.I
)


def _whisper_installed() -> bool:
    try:
        import faster_whisper  # noqa: F401
        import numpy  # noqa: F401
        import sounddevice  # noqa: F401
        return True
    except ImportError:
        return False


class VoiceService:
    """Two ears:
       - 'windows': Windows' own recognizer. Starts instantly, nothing to download.
       - 'whisper': accurate offline model (one-time download). In 'auto' mode AIRA starts with the
         Windows ear and switches to Whisper by itself as soon as the model is ready."""

    def __init__(self):
        self._listener = None
        self._win = None
        self._engine = ""
        self._queue: "queue.Queue" = queue.Queue(maxsize=6)
        self._worker = None
        self._lock = threading.RLock()
        self._loading = False

    # ---------- the speech model (Whisper) ----------
    def _set_model(self, status: str, detail: str = ""):
        hub.model = {"status": status, "detail": detail}
        hub.emit({"type": "model", **hub.model})

    def _set_engine(self, name: str):
        self._engine = name
        hub.engine = name
        hub.emit({"type": "engine", "name": name})

    def startup(self):
        """Backend start: get Whisper ready in the background, unless you chose the Windows voice only."""
        if get_setting("voice_engine") != "windows":
            self.preload()

    def preload(self):
        if self._loading:
            return
        self._loading = True

        def run():
            stop = threading.Event()

            def watch():
                while not stop.wait(1.5):
                    size, total = stt.model_size_mb(), stt.expected_mb()
                    if size < total * 0.97:
                        self._set_model("loading", f"Better voice downloading (one time): {size} of about {total} MB")
                    else:
                        self._set_model("loading", "Loading the better voice into memory (10 to 30 seconds)...")

            threading.Thread(target=watch, daemon=True).start()
            try:
                self._set_model("loading", "Getting the better voice (Whisper) ready...")
                stt.load()
                self._set_model("loading", "Warming up...")
                stt.warm_up()
                self._set_model("ready")
                self._maybe_switch_to_whisper()
            except ImportError:
                self._set_model("unavailable", MISSING_MSG)
            except Exception as exc:
                self._set_model("error", f"Could not load the voice model: {exc}")
            finally:
                stop.set()
                self._loading = False

        threading.Thread(target=run, daemon=True).start()

    def _maybe_switch_to_whisper(self):
        with self._lock:
            if state.listening and self._engine == "windows" and get_setting("voice_engine") == "auto":
                self._stop_ears()
                self._start_whisper_ear()
                hub.emit({"type": "notice", "text": "The accurate Whisper voice is ready now. I switched to it."})

    # ---------- ears ----------
    def _stop_ears(self):
        if self._listener:
            self._listener.stop()
            self._listener = None
        if self._win:
            self._win.stop()
            self._win = None

    def _ensure_worker(self):
        if self._worker is None:
            self._worker = threading.Thread(target=self._worker_loop, daemon=True)
            self._worker.start()

    def _start_whisper_ear(self):
        self._ensure_worker()
        self._listener = Listener(self._on_audio, self._on_level, self._on_error)
        self._listener.start()
        self._set_engine("whisper")

    def _start_windows_ear(self):
        self._ensure_worker()
        self._win = WinSpeech(self._on_win_text, self._on_win_error)
        self._win.start()
        self._set_engine("windows")

    def start_listening(self):
        with self._lock:
            if state.listening:
                return True, None
            choice = get_setting("voice_engine")
            whisper_ok = _whisper_installed()
            whisper_ready = whisper_ok and hub.model.get("status") == "ready"

            if choice == "whisper":
                if not whisper_ok:
                    self._set_model("unavailable", MISSING_MSG)
                    return False, MISSING_MSG
                use = "whisper"
            elif choice == "windows":
                use = "windows"
            else:                                       # auto
                use = "whisper" if whisper_ready else "windows"
                if get_setting("language") != "en" and whisper_ok:
                    use = "whisper"                     # the Windows ear understands only English

            if use == "whisper":
                self._start_whisper_ear()
                if hub.model.get("status") in ("idle", "error", "unavailable"):
                    self.preload()
            else:
                self._start_windows_ear()
                if choice == "auto" and whisper_ok and hub.model.get("status") in ("idle", "error"):
                    self.preload()
            state.listening = True
            emit_state()
            return True, None

    def stop_speaking(self):
        with self._lock:
            stopper = getattr(tts, "stop", None)
            if callable(stopper):
                try:
                    stopper()
                except Exception:
                    pass
            state.speaking = False
            state.speaking_ended = time.time()
            emit_state()

    def stop_listening(self):
        with self._lock:
            self._stop_ears()
            if state.listening:
                state.listening = False
                emit_state()
            self._set_engine("")
            hub.emit({"type": "level", "value": 0.0})

    def restart_if_listening(self):
        """Settings changed (for example the voice engine): listen again with the new setting."""
        if state.listening:
            self.stop_listening()
            self.start_listening()

    def toggle(self):
        if state.listening:
            self.stop_listening()
            return False, None
        return self.start_listening()

    # ---------- callbacks ----------
    def _on_level(self, value: float):
        hub.emit({"type": "level", "value": round(value, 3)})

    def _format_mic_error(self, message: str) -> str:
        msg = (message or "").strip()
        lower = msg.lower()
        if "access denied" in lower or "permission" in lower:
            return "Microphone access is blocked. Allow it in Windows settings and try again."
        if "-9999" in lower or "mme error" in lower or "inputstream" in lower or "capture audio" in lower or "device" in lower:
            return "Microphone could not start (device busy or unavailable). Check Windows mic settings and try again."
        return msg or "Microphone problem. Allow access in Windows settings and try again."

    def _on_error(self, message: str):
        self._listener = None
        state.listening = False
        emit_state()
        formatted = self._format_mic_error(message)
        hub.emit({"type": "error", "text": formatted})

    def _on_audio(self, audio):
        try:
            self._queue.put_nowait(audio)
        except queue.Full:
            pass

    def _on_win_text(self, text: str):
        if state.speaking or time.time() - state.speaking_ended < 1.2:     # that was my own voice
            return
        try:
            self._queue.put_nowait(("text", text))
        except queue.Full:
            pass

    def _on_win_error(self, message: str):
        self._win = None
        state.listening = False
        emit_state()
        hub.emit({"type": "error", "text": self._format_mic_error(message)})

    # ---------- processing ----------
    def _apply_wake_word(self, text: str):
        if not get_setting("require_wake_word"):
            return text
        m = WAKE_RE.match(text)
        if not m:
            return None
        rest = text[m.end():].strip()
        return rest or "Yes?"

    def _worker_loop(self):
        from ..brain import intent_router

        while True:
            item = self._queue.get()
            if not state.listening:
                continue
            state.busy = True
            emit_state()
            started = time.time()
            try:
                if isinstance(item, tuple):            # already text (Windows voice)
                    text = item[1]
                else:
                    text = stt.transcribe(item)        # audio (Whisper)
            except ImportError:
                state.busy = False
                emit_state()
                hub.emit({"type": "error", "text": MISSING_MSG})
                continue
            except Exception as exc:
                state.busy = False
                emit_state()
                hub.emit({"type": "error", "text": f"Speech recognition failed: {exc}"})
                continue

            if text:
                hub.emit({"type": "heard", "text": text, "seconds": round(time.time() - started, 1)})
            text = self._apply_wake_word(text) if text else None
            if not text:
                state.busy = False
                emit_state()
                continue
            if text == "Yes?":
                state.busy = False
                emit_state()
                tts.speak("Yes?")
                continue
            intent_router.handle(text, "voice")


voice = VoiceService()