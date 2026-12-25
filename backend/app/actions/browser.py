"""Browser helpers. Key idea: if a browser is ALREADY in front (for example the Chrome you just opened),
AIRA keeps working inside it. YouTube search/play happen in the same tab, not in a new Edge window."""
import re
import subprocess
import sys
import time
import webbrowser
from urllib.parse import quote_plus

from . import keyboard
from .window_control import ghost

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

_EXE = {"chrome": "chrome", "edge": "msedge", "firefox": "firefox"}
_BROWSER_TITLE = re.compile(r"(google chrome|microsoft.?edge|mozilla firefox)\s*$", re.I)

_SKIP_OCR = {
    "shorts", "summary", "4k", "subtitles", "filters", "filter", "live",
    "new", "products", "official", "trailer", "watch", "share", "save",
}


def _title() -> str:
    return re.sub(r"[\u200b-\u200f\u2060\ufeff]", "", keyboard.foreground_title())


def foreground_browser() -> str | None:
    m = _BROWSER_TITLE.search(_title())
    if not m:
        return None
    name = m.group(1).lower()
    return "chrome" if "chrome" in name else ("firefox" if "firefox" in name else "edge")


def foreground_is_youtube() -> bool:
    return foreground_browser() is not None and "youtube" in _title().lower()


def _available(exe: str) -> bool:
    if sys.platform != "win32":
        return False
    import winreg

    key = rf"SOFTWARE\Microsoft\Windows\CurrentVersion\App Paths\{exe}.exe"
    for hive in (winreg.HKEY_LOCAL_MACHINE, winreg.HKEY_CURRENT_USER):
        try:
            winreg.CloseKey(winreg.OpenKey(hive, key))
            return True
        except OSError:
            continue
    return False


def launch(browser: str) -> tuple[bool, str]:
    """Opens a browser window. If that browser is not installed, opens the default one and says so."""
    if browser in _EXE and _available(_EXE[browser]):
        subprocess.Popen(["cmd", "/c", "start", "", _EXE[browser]], creationflags=CREATE_NO_WINDOW)
        return True, f"Opening {browser.title()}."
    webbrowser.open("about:blank")
    return True, f"{browser.title()} is not installed on this laptop, so I opened your default browser instead."


def _navigate(url: str, new_tab: bool):
    keyboard.press("ctrl", "t" if new_tab else "l")
    time.sleep(0.6)
    keyboard.type_text(url)
    time.sleep(0.25)
    keyboard.press("enter")


def open_url(url: str, browser: str | None = None) -> str:
    """Opens a URL. Uses the browser that is already in front when possible (same tab for YouTube-to-YouTube)."""
    front = foreground_browser()
    if front and (browser is None or browser == front):
        same_tab = "youtube" in _title().lower() and "youtube.com" in url
        _navigate(url, new_tab=not same_tab)
        return front
    if browser in _EXE and _available(_EXE[browser]):
        subprocess.Popen(["cmd", "/c", "start", "", _EXE[browser], url], creationflags=CREATE_NO_WINDOW)
        return browser
    webbrowser.open(url)
    return "default browser"


def focus_or_open_edge(url: str | None = None) -> tuple[bool, str]:
    hwnd = keyboard.find_window(lambda t: "edge" in t or "microsoft edge" in t)
    if hwnd and keyboard.focus_window(hwnd):
        if url:
            _navigate(url, new_tab=False)
        return True, "Microsoft Edge is ready."
    if _available("msedge"):
        args = ["cmd", "/c", "start", "", "msedge"] + ([url] if url else [])
        subprocess.Popen(args, creationflags=CREATE_NO_WINDOW)
        time.sleep(1.2)
        return True, "Opened Microsoft Edge."
    target = url or "https://www.bing.com"
    webbrowser.open(target)
    return True, "Opened default browser."


def search_query(query: str, browser_name: str | None = "edge") -> tuple[bool, str]:
    target_browser = browser_name or foreground_browser() or "edge"
    url = f"https://www.google.com/search?q={quote_plus(query)}"
    if target_browser == "edge":
        focus_or_open_edge(url)
    else:
        open_url(url, target_browser)
    return True, f"Searched for {query}."


def click_first_result(prefer_youtube: bool = False) -> tuple[bool, str]:
    left, top, right, bottom = keyboard.window_rect()
    if right - left <= 0 or bottom - top <= 0:
        return False, "No active browser window found."
    keyboard.press("escape")
    time.sleep(0.15)

    # 1) Prefer OCR inside the main results column so floating bars / badges don't intercept the click.
    if prefer_youtube:
        try:
            from . import screen

            with ghost():
                data = screen.scan()
            origin_x = data.get("left", 0)
            origin_y = data.get("top", 0)
            candidates = []
            for w in data.get("words") or []:
                txt = (w.get("t") or "").strip()
                cx = origin_x + w.get("x", 0) + w.get("w", 0) // 2
                cy = origin_y + w.get("y", 0) + w.get("h", 0) // 2
                if len(txt) < 3 or txt.lower() in _SKIP_OCR:
                    continue
                if re.fullmatch(r"\d+[:.]\d+|\d+[kmb]?|\d+\s*(?:views?|ago|days?|months?|years?)", txt, re.I):
                    continue
                if left + int((right - left) * 0.28) <= cx <= right - int((right - left) * 0.18):
                    if top + int((bottom - top) * 0.10) <= cy <= bottom - int((bottom - top) * 0.22):
                        candidates.append((cy, cx))
            if candidates:
                candidates.sort()
                cy, cx = candidates[0]
                with ghost():
                    keyboard.click_at(cx, cy)
                return True, "Opened the first video."
        except Exception:
            pass

    # 2) Fallback: click the first thumbnail/title zone above the floating bar.
    x = int(left + (right - left) * (0.26 if prefer_youtube else 0.32))
    y = int(top + (bottom - top) * (0.24 if prefer_youtube else 0.36))
    with ghost():
        keyboard.click_at(x, y)
    return True, "Opened the first result."


def browser_nav(action: str) -> tuple[bool, str]:
    shortcuts = {
        "back": ("alt", "left"),
        "forward": ("alt", "right"),
        "new_tab": ("ctrl", "t"),
        "close_tab": ("ctrl", "w"),
    }
    keys = shortcuts.get(action)
    if not keys:
        return False, f"Unknown browser action: {action}"
    keyboard.press(*keys)
    return True, f"Browser {action.replace('_', ' ')}."


def google(query: str, browser: str | None = None):
    open_url(f"https://www.google.com/search?q={quote_plus(query)}", browser)


def youtube_results(query: str, browser: str | None = None):
    open_url(f"https://www.youtube.com/results?search_query={quote_plus(query)}", browser)