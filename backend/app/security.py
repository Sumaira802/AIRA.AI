"""Protection for the phone connection. The laptop itself (127.0.0.1) needs nothing.
A phone on the same Wi-Fi must send the PIN that "python run.py --lan" prints."""
import secrets

from .database import get_setting

LOOPBACK = {"127.0.0.1", "::1", "localhost"}


def allowed(client_host: str | None, pin: str | None) -> bool:
    if (client_host or "") in LOOPBACK:
        return True
    expected = str(get_setting("lan_pin") or "")
    return bool(expected) and secrets.compare_digest(str(pin or ""), expected)
