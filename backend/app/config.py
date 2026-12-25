from pathlib import Path

from .languages import ANSWER_KEYS, RECOGNITION_CODES

BASE_DIR = Path(__file__).resolve().parent.parent
DB_PATH = BASE_DIR / "aira.db"
MODELS_DIR = BASE_DIR / "models"
ICONS_DIR = BASE_DIR / "icons"            # icons you teach AIRA ("learn this icon as play")
DOCS_DIR = Path.home() / "Documents" / "AIRA"

MODELS_DIR.mkdir(exist_ok=True)
ICONS_DIR.mkdir(exist_ok=True)
DOCS_DIR.mkdir(parents=True, exist_ok=True)

SAMPLE_RATE = 16000
DEFAULT_COUNTRY_CODE = "92"  # used when a saved number starts with a single 0

DEFAULT_SETTINGS = {
    "language": "en",              # the language you speak: en | ur | hi | ar | ... | auto
    "whisper_model": "fast",       # fast | tiny | base | small | medium
    "speak_replies": "true",
    "lan_pin": "",                 # the PIN a phone must send when it connects over Wi-Fi (made by: python run.py --lan)
    "live_typing": "false",        # assignments are typed live in Word / WPS
    "require_wake_word": "false",
    "confirm_messages": "true",    # ask yes/no before sending a message or starting a call
    "ollama_model": "qwen2.5:3b",
    "answer_language": "auto",     # auto = same language as you speak or write | english | urdu | roman urdu | ...
    "dock_side": "right",          # left | right
    "always_on_top": "true",
    "voice_engine": "auto",        # auto = Windows voice instantly, Whisper when it is ready | windows | whisper
    "mic_device": "default",       # a number from the mic test, or "default"
    "lock_position": "false",    # false = you can drag the big window around
    # WhatsApp call buttons: distance from the window's right / top edge (say "calibrate voice call" to change)
    "wa_voice_dx": "182", "wa_voice_dy": "88",
    "wa_video_dx": "252", "wa_video_dy": "88",
}
BOOL_KEYS = {"live_typing", "speak_replies", "require_wake_word", "confirm_messages", "always_on_top", "lock_position"}
CHOICES = {
    "language": RECOGNITION_CODES,
    "answer_language": ANSWER_KEYS,
    "whisper_model": {"fast", "tiny", "base", "small", "medium"},
    "dock_side": {"left", "right"},
    "voice_engine": {"auto", "windows", "whisper"},
}
