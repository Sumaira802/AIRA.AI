"""Windows UI Automation (through pywinauto): press buttons and menu items by their name.
Precise and fast in normal desktop apps (Notepad, WPS, Settings). Optional: needs pip install pywinauto."""
import ctypes
import re
import sys

SLOW_TREES = ("chrome", "edge", "firefox", "whatsapp")     # huge web content: the screen reader (OCR) is better there


def _window():
    from pywinauto import Desktop

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    return Desktop(backend="uia").window(handle=hwnd)


def available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import pywinauto  # noqa: F401
        return True
    except ImportError:
        return False


def click_named(name: str, timeout: float = 0.6) -> bool:
    """Click the control whose name is exactly `name` in the front window. False if not found."""
    if not available():
        return False
    try:
        win = _window()
        title = win.window_text().lower()
        if any(k in title for k in SLOW_TREES):
            return False
        pattern = r"(?i)^\s*" + re.escape(name) + r"\s*$"
        el = win.child_window(title_re=pattern)
        if el.exists(timeout=timeout):
            el.click_input()
            return True
    except Exception:
        return False
    return False
