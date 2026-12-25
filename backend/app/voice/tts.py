import queue
import subprocess
import sys
import tempfile
import threading
import time
from pathlib import Path

from ..config import MODELS_DIR
from ..state import state
from ..ws.manager import emit_state

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_SCRIPT = (
    "[Console]::InputEncoding=[Text.Encoding]::UTF8;"
    "Add-Type -AssemblyName System.Speech;"
    "$s=New-Object System.Speech.Synthesis.SpeechSynthesizer;"
    "while(($l=[Console]::In.ReadLine()) -ne $null){"
    "if($l){"
    "$s.Speak($l);[Console]::Out.WriteLine('done');[Console]::Out.Flush()}}"
)

_q: "queue.Queue[tuple[str, str]]" = queue.Queue()
_proc = None
_player = None
_thread = None
_guard = threading.Lock()
_cancel = threading.Event()
_cultures: set[str] | None = None


def _piper_model() -> Path | None:
    folder = MODELS_DIR / "piper"
    if folder.is_dir():
        for f in sorted(folder.glob("*.onnx")):
            return f
    return None


def installed_cultures() -> set[str]:
    global _cultures
    if _cultures is None:
        found: set[str] = set()
        try:
            out = subprocess.run(
                ["powershell", "-NoProfile", "-NonInteractive", "-Command",
                 "Add-Type -AssemblyName System.Speech;"
                 "(New-Object System.Speech.Synthesis.SpeechSynthesizer).GetInstalledVoices()|"
                 "ForEach-Object{$_.VoiceInfo.Culture.Name}"],
                capture_output=True, text=True, timeout=20, creationflags=CREATE_NO_WINDOW,
            ).stdout
            found = {line.strip().split("-")[0].lower() for line in out.splitlines() if line.strip()}
        except Exception:
            pass
        _cultures = found or {"en"}
    return _cultures


def can_speak(culture: str = "en") -> bool:
    return True


def _say_piper(text: str, model: Path) -> bool:
    import winsound

    wav = Path(tempfile.gettempdir()) / "aira_voice.wav"
    try:
        subprocess.run(
            [sys.executable, "-m", "piper", "-m", str(model), "-f", str(wav)],
            input=text.encode("utf-8"), capture_output=True, timeout=40, creationflags=CREATE_NO_WINDOW,
        )
        if not wav.exists() or wav.stat().st_size < 1000:
            return False
        winsound.PlaySound(str(wav), winsound.SND_FILENAME)
        return True
    except Exception:
        return False


def _ensure_proc():
    global _proc
    if _proc is None or _proc.poll() is not None:
        _proc = subprocess.Popen(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", _SCRIPT],
            stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.DEVNULL,
            creationflags=CREATE_NO_WINDOW,
        )
    return _proc


def _say_windows(text: str, lang: str = "en"):
    global _proc
    proc = _ensure_proc()
    line = text.replace("\r", " ").replace("\n", " ")
    proc.stdin.write((line + "\n").encode("utf-8"))
    proc.stdin.flush()
    done = threading.Event()

    def wait_line():
        try:
            proc.stdout.readline()
        finally:
            done.set()

    threading.Thread(target=wait_line, daemon=True).start()
    if not done.wait(timeout=6 + len(text) / 8):
        try:
            proc.kill()
        except Exception:
            pass
        _proc = None


def _worker():
    while True:
        text, _ = _q.get()
        state.speaking = True
        state.speaking_since = time.time()
        emit_state()
        try:
            if not _cancel.is_set():
                model = _piper_model()
                if not (model and _say_piper(text, model)):
                    _say_windows(text, "en")
        except Exception:
            pass
        if _q.empty():
            time.sleep(0.25)
            state.speaking = False
            state.speaking_ended = time.time()
            emit_state()


def voice_for(text: str, culture: str = "en") -> str:
    return "en"


def speak(text: str, limit: int = 220, lang: str = "en") -> bool:
    global _thread
    if sys.platform != "win32" or not text:
        return False
    _cancel.clear()
    with _guard:
        if _thread is None:
            _thread = threading.Thread(target=_worker, daemon=True)
            _thread.start()
    _q.put((text[:limit], "en"))
    return True


def cancel() -> None:
    global _proc
    _cancel.set()
    try:
        while True:
            _q.get_nowait()
    except queue.Empty:
        pass
    if _player is not None and _player.poll() is None:
        try:
            _player.kill()
        except Exception:
            pass
    if _proc is not None and _proc.poll() is None:
        try:
            _proc.kill()
        except Exception:
            pass
        _proc = None
    if sys.platform == "win32":
        try:
            import winsound

            winsound.PlaySound(None, winsound.SND_PURGE)
        except Exception:
            pass
    state.speaking = False
    emit_state()


def wait_idle(timeout: float = 90.0) -> None:
    end = time.time() + timeout
    time.sleep(0.15)
    while time.time() < end and (not _q.empty() or state.speaking) and not _cancel.is_set():
        time.sleep(0.1)


def shutdown():
    if _proc is not None and _proc.poll() is None:
        _proc.terminate()