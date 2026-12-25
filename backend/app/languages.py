LANGS = {
    "english": ("English", "en", "en", False, True),
}

RECOGNITION = [("en", "English")]
RECOGNITION_CODES = {"en"}
ANSWER = [("english", "English")]
ANSWER_KEYS = {"english"}


def detect(text: str) -> tuple[str | None, str]:
    return None, " ".join(text.split())


def instruction(key: str | None) -> str:
    return "Write strictly in English. Keep program code, formulas, and technical terms in English."


def is_rtl(key: str | None) -> bool:
    return False


def is_latin(key: str | None) -> bool:
    return True


def voice_culture(key: str | None) -> str:
    return "en"