"""Offline speech-to-text with faster-whisper. The model is downloaded once, then works offline."""
import os
import threading

from ..config import MODELS_DIR
from ..database import get_setting, list_contacts

_model = None
_model_key = None
_lock = threading.Lock()

HALLUCINATIONS = {
    "you", "thanks for watching", "thank you for watching", "subtitles by the amara.org community",
    "hmm", "uh", "um", "mm", "the",
}


EXPECTED_MB = {"tiny": 75, "tiny.en": 75, "base": 145, "base.en": 145, "small": 484, "small.en": 484,
               "medium": 1530, "medium.en": 1530, "distil-small.en": 330}


def model_name() -> str:
    """'fast' = distil-small.en (about twice as quick as small, English). Other languages use 'small'."""
    name = get_setting("whisper_model")
    lang = get_setting("language")
    if name == "fast":
        return "distil-small.en" if lang == "en" else "small"
    if lang == "en" and name in ("tiny", "base", "small", "medium"):
        return name + ".en"        # English-only models are faster and more accurate for English
    return name


_model_name = model_name


def expected_mb() -> int:
    return EXPECTED_MB.get(model_name(), 500)


def model_size_mb() -> int:
    """How much of the current model is already on this laptop (counts a download in progress too)."""
    name = model_name()
    folders = (f"faster-whisper-{name}", "faster-" + name.replace("distil-", "distil-whisper-"))
    total = 0
    for d in MODELS_DIR.glob("models--*"):
        if d.name.endswith(folders):
            total += sum(f.stat().st_size for f in d.rglob("*") if f.is_file())
    return total // (1024 * 1024)


def load():
    """Load (and on first run download) the model. Raises ImportError if faster-whisper is missing."""
    global _model, _model_key
    from faster_whisper import WhisperModel

    name = model_name()
    with _lock:
        if _model is not None and _model_key == name:
            return _model
        local = MODELS_DIR / "local" / name              # a model you copied here by hand: no internet needed
        source = str(local) if (local / "model.bin").exists() else name
        _model = WhisperModel(
            source, device="cpu", compute_type="int8",
            download_root=str(MODELS_DIR), cpu_threads=os.cpu_count() or 4,
        )
        _model_key = name
        return _model


def _hotwords() -> str:
    names = " ".join(c["name"] for c in list_contacts()[:30])
    return ("Aira WhatsApp YouTube Chrome Edge Notepad " + names).strip()


def _boost(audio):
    """Quiet microphones: bring the loudest part up to a good level so Whisper hears it properly."""
    import numpy as np

    peak = float(np.max(np.abs(audio))) if audio.size else 0.0
    if 0.002 < peak < 0.6:
        audio = np.clip(audio * (0.8 / peak), -1.0, 1.0).astype("float32")
    return audio


def transcribe(audio) -> str:
    model = load()
    lang = get_setting("language")
    audio = _boost(audio)
    options = dict(
        language=None if lang == "auto" else lang,
        beam_size=1,
        vad_filter=True,
        vad_parameters={"min_silence_duration_ms": 300},
        condition_on_previous_text=False,
        without_timestamps=True,
        temperature=0.0,
    )
    try:                                              # 'hotwords' nudges Whisper toward names without leaking text
        segments, _info = model.transcribe(audio, hotwords=_hotwords(), **options)
    except TypeError:
        segments, _info = model.transcribe(audio, **options)
    text = " ".join(s.text.strip() for s in segments).strip()
    if text.lower().strip(" .!?") in HALLUCINATIONS:
        return ""
    return text


def warm_up() -> None:
    """The very first recognition is slow (it prepares itself). Do that now, on silence, so your first command is quick."""
    import numpy as np

    transcribe(np.zeros(16000, dtype="float32"))
