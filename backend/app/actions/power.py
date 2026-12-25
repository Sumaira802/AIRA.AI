import ctypes
import subprocess
import sys

from . import keyboard

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def lock():
    if sys.platform == "win32":
        ctypes.windll.user32.LockWorkStation()


def shutdown(delay: int = 20):
    subprocess.run(["shutdown", "/s", "/t", str(delay)], creationflags=CREATE_NO_WINDOW)


def restart(delay: int = 20):
    subprocess.run(["shutdown", "/r", "/t", str(delay)], creationflags=CREATE_NO_WINDOW)


def cancel_shutdown() -> bool:
    return subprocess.run(["shutdown", "/a"], capture_output=True, creationflags=CREATE_NO_WINDOW).returncode == 0


def screenshot():
    keyboard.press("win", "printscreen")   # saved in Pictures\Screenshots
