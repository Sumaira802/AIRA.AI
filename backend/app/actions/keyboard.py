"""Keyboard / mouse control with plain ctypes (Windows only, no extra packages)."""
import ctypes
import sys
import threading
import time

IS_WIN = sys.platform == "win32"
user32 = ctypes.windll.user32 if IS_WIN else None
if IS_WIN:
    try:
        user32.SetProcessDPIAware()      # real pixel coordinates, matches the screen scanner
    except Exception:
        pass

KEYEVENTF_EXTENDED = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

_io_lock = threading.RLock()

VK = {
    "enter": 0x0D, "escape": 0x1B, "esc": 0x1B, "tab": 0x09, "backspace": 0x08, "delete": 0x2E,
    "space": 0x20, "up": 0x26, "down": 0x28, "left": 0x25, "right": 0x27, "home": 0x24, "end": 0x23,
    "pageup": 0x21, "pagedown": 0x22, "ctrl": 0x11, "shift": 0x10, "alt": 0x12, "win": 0x5B,
    "f4": 0x73, "f5": 0x74, "f11": 0x7A, "printscreen": 0x2C,
    "capslock": 0x14, "insert": 0x2D, "numlock": 0x90, "apps": 0x5D,
    "period": 0xBE, "comma": 0xBC, "equals": 0xBB, "minus": 0xBD, "semicolon": 0xBA, "slash": 0xBF,
    "f1": 0x70, "f2": 0x71, "f3": 0x72, "f6": 0x75, "f7": 0x76, "f8": 0x77, "f9": 0x78, "f10": 0x79, "f12": 0x7B,
    "volume_up": 0xAF, "volume_down": 0xAE, "volume_mute": 0xAD,
    "play_pause": 0xB3, "next_track": 0xB0, "prev_track": 0xB1,
}
EXTENDED = {0x21, 0x22, 0x23, 0x24, 0x25, 0x26, 0x27, 0x28, 0x2D, 0x2E, 0x5B}

if IS_WIN:
    from ctypes import wintypes

    ULONG_PTR = ctypes.c_ulonglong if ctypes.sizeof(ctypes.c_void_p) == 8 else ctypes.c_ulong

    class _KEYBDINPUT(ctypes.Structure):
        _fields_ = [
            ("wVk", wintypes.WORD),
            ("wScan", wintypes.WORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _MOUSEINPUT(ctypes.Structure):
        _fields_ = [
            ("dx", wintypes.LONG),
            ("dy", wintypes.LONG),
            ("mouseData", wintypes.DWORD),
            ("dwFlags", wintypes.DWORD),
            ("time", wintypes.DWORD),
            ("dwExtraInfo", ULONG_PTR),
        ]

    class _INPUTUNION(ctypes.Union):
        _fields_ = [("ki", _KEYBDINPUT), ("mi", _MOUSEINPUT)]

    class _INPUT(ctypes.Structure):
        _fields_ = [("type", wintypes.DWORD), ("i", _INPUTUNION)]

    user32.SendInput.argtypes = (wintypes.UINT, ctypes.POINTER(_INPUT), ctypes.c_int)
    user32.SendInput.restype = wintypes.UINT


def _vk(key: str) -> int:
    key = key.lower()
    if key in VK:
        return VK[key]
    if len(key) == 1:
        return ord(key.upper())
    raise ValueError(f"Unknown key: {key}")


def _event(vk: int, up: bool = False):
    flags = (KEYEVENTF_EXTENDED if vk in EXTENDED else 0) | (KEYEVENTF_KEYUP if up else 0)
    user32.keybd_event(vk, 0, flags, 0)


def press(*keys: str, delay: float = 0.02):
    """press('ctrl', 'c') holds ctrl, taps c, releases both."""
    if not IS_WIN:
        return
    with _io_lock:
        vks = [_vk(k) for k in keys]
        for v in vks:
            _event(v)
        time.sleep(delay)
        for v in reversed(vks):
            _event(v, up=True)


def _send_unicode_unit(unit: int):
    pair = (_INPUT * 2)(
        _INPUT(type=INPUT_KEYBOARD, i=_INPUTUNION(ki=_KEYBDINPUT(0, unit, KEYEVENTF_UNICODE, 0, 0))),
        _INPUT(type=INPUT_KEYBOARD, i=_INPUTUNION(ki=_KEYBDINPUT(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0, 0))),
    )
    sent = user32.SendInput(2, pair, ctypes.sizeof(_INPUT))
    if sent != 2:
        # fallback for edge-case windows / IME surfaces
        user32.keybd_event(0, unit, KEYEVENTF_UNICODE, 0)
        user32.keybd_event(0, unit, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP, 0)


def type_text(text: str, delay: float = 0.008):
    if not IS_WIN or not text:
        return
    normalized = text.replace("\r\n", "\n").replace("\r", "\n")
    with _io_lock:
        for ch in normalized:
            if ch == "\n":
                press("enter", delay=0.015)
                time.sleep(max(delay, 0.01))
                continue
            data = ch.encode("utf-16-le")
            for i in range(0, len(data), 2):
                unit = int.from_bytes(data[i:i + 2], "little")
                _send_unicode_unit(unit)
            if delay > 0:
                time.sleep(delay)


def scroll(clicks: int):
    """Positive scrolls up, negative scrolls down."""
    if not IS_WIN:
        return
    user32.mouse_event(0x0800, 0, 0, (clicks * 120) & 0xFFFFFFFF, 0)


def scroll_at(clicks: int, x: int | None = None, y: int | None = None):
    """Scroll up/down at an optional screen coordinate (positive = up, negative = down)."""
    if not IS_WIN:
        return
    if x is not None and y is not None:
        move_to(x, y)
        time.sleep(0.06)
    scroll(clicks)


def click(button: str = "left", double: bool = False):
    if not IS_WIN:
        return
    down, up = (0x0002, 0x0004) if button == "left" else (0x0008, 0x0010)
    with _io_lock:
        for _ in range(2 if double else 1):
            user32.mouse_event(down, 0, 0, 0, 0)
            user32.mouse_event(up, 0, 0, 0, 0)
            time.sleep(0.05)


def foreground_title() -> str:
    if not IS_WIN:
        return ""
    hwnd = user32.GetForegroundWindow()
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def cursor_pos() -> tuple[int, int]:
    if not IS_WIN:
        return 0, 0
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return pt.x, pt.y


def screen_size() -> tuple[int, int]:
    if not IS_WIN:
        return 1920, 1080
    return user32.GetSystemMetrics(0), user32.GetSystemMetrics(1)


def move_to(x: int, y: int):
    if IS_WIN:
        user32.SetCursorPos(int(x), int(y))


def move_by(dx: int, dy: int):
    x, y = cursor_pos()
    w, h = screen_size()
    move_to(max(0, min(w - 1, x + dx)), max(0, min(h - 1, y + dy)))


def click_at(x: int, y: int, button: str = "left", double: bool = False):
    move_to(x, y)
    time.sleep(0.08)
    click(button, double)


def window_rect() -> tuple[int, int, int, int]:
    """Left, top, right, bottom of the VISIBLE front window (real pixels, without Windows' invisible border)."""
    if not IS_WIN:
        return 0, 0, 1920, 1080
    hwnd = user32.GetForegroundWindow()
    rect = wintypes.RECT()
    try:
        ok = ctypes.windll.dwmapi.DwmGetWindowAttribute(hwnd, 9, ctypes.byref(rect), ctypes.sizeof(rect)) == 0
    except Exception:
        ok = False
    if not ok:
        user32.GetWindowRect(hwnd, ctypes.byref(rect))
    return rect.left, rect.top, rect.right, rect.bottom


def find_window(match) -> int | None:
    """The handle of a visible window whose (lowercase) title makes match(title) true. AIRA's own window is skipped."""
    if not IS_WIN:
        return None
    found: list[int] = []
    proc = ctypes.WINFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p)

    def callback(hwnd, _lparam):
        if user32.IsWindowVisible(hwnd):
            length = user32.GetWindowTextLengthW(hwnd)
            if length:
                buf = ctypes.create_unicode_buffer(length + 1)
                user32.GetWindowTextW(hwnd, buf, length + 1)
                title = buf.value.lower()
                if "aira.ai" not in title and match(title):
                    found.append(hwnd)
        return True

    user32.EnumWindows(proc(callback), 0)
    return found[0] if found else None


def focus_window(hwnd: int) -> bool:
    """Windows normally refuses to let a background program bring a window forward. Tapping Alt first allows it."""
    if not IS_WIN or not hwnd:
        return False
    with _io_lock:
        user32.ShowWindow(hwnd, 9)
        user32.keybd_event(0x12, 0, 0, 0)
        user32.SetForegroundWindow(hwnd)
        user32.keybd_event(0x12, 0, KEYEVENTF_KEYUP, 0)
        user32.BringWindowToTop(hwnd)
        time.sleep(0.3)
        return user32.GetForegroundWindow() == hwnd