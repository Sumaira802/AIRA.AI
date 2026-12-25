import subprocess
import sys

from . import keyboard

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# Each Windows volume key press changes the volume by 2 percent.
STEP = 2


def volume_change(percent: int, up: bool = True):
    presses = max(1, round(percent / STEP))
    key = "volume_up" if up else "volume_down"
    for _ in range(presses):
        keyboard.press(key, delay=0.004)


def set_volume(percent: int):
    percent = max(0, min(100, percent))
    for _ in range(50):          # go to zero first
        keyboard.press("volume_down", delay=0.004)
    for _ in range(round(percent / STEP)):
        keyboard.press("volume_up", delay=0.004)


def toggle_mute():
    keyboard.press("volume_mute")


def media_key(name: str):
    keyboard.press(name)


def _ps(command: str, timeout: int = 15):
    return subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command", command],
        capture_output=True, text=True, timeout=timeout, creationflags=CREATE_NO_WINDOW,
    )


def get_brightness() -> int | None:
    try:
        out = _ps("(Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightness).CurrentBrightness")
        return int(out.stdout.strip().splitlines()[0])
    except Exception:
        return None


def set_brightness(percent: int) -> bool:
    percent = max(0, min(100, percent))
    cmd = (
        "Get-CimInstance -Namespace root/WMI -ClassName WmiMonitorBrightnessMethods | "
        f"Invoke-CimMethod -MethodName WmiSetBrightness -Arguments @{{Timeout=[uint32]1;Brightness=[byte]{percent}}}"
    )
    try:
        return _ps(cmd).returncode == 0
    except Exception:
        return False
