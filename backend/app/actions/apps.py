import difflib
import os
import re
import shutil
import subprocess
import sys
import time
import webbrowser
from pathlib import Path

from ..config import DOCS_DIR
from . import browser as _browser
from . import keyboard

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0

# names -> (what to launch, process name for closing)
_APP_LIST = [
    (["notepad"], "notepad.exe", "notepad.exe"),
    (["calculator", "calc"], "calc.exe", "CalculatorApp.exe"),
    (["paint", "ms paint"], "mspaint.exe", "mspaint.exe"),
    (["chrome", "google chrome"], "chrome", "chrome.exe"),
    (["edge", "microsoft edge"], "msedge", "msedge.exe"),
    (["firefox"], "firefox", "firefox.exe"),
    (["word", "ms word", "microsoft word"], "winword", "WINWORD.EXE"),
    (["excel", "ms excel", "microsoft excel"], "excel", "EXCEL.EXE"),
    (["powerpoint", "ms powerpoint", "microsoft powerpoint"], "powerpnt", "POWERPNT.EXE"),
    (["file explorer", "explorer", "files", "my computer", "this pc"], "explorer.exe", ""),
    (["command prompt", "cmd", "terminal"], "cmd.exe", "cmd.exe"),
    (["task manager"], "taskmgr.exe", "Taskmgr.exe"),
    (["settings", "windows settings"], "ms-settings:", "SystemSettings.exe"),
    (["whatsapp"], "whatsapp:", "WhatsApp.exe"),
    (["spotify"], "spotify:", "Spotify.exe"),
    (["vs code", "visual studio code", "code"], "code", "Code.exe"),
    (["camera"], "microsoft.windows.camera:", "WindowsCamera.exe"),
    (["snipping tool"], "snippingtool.exe", "SnippingTool.exe"),
    (["vlc"], "vlc", "vlc.exe"),
    (["wps", "wps office", "wps writer", "writer"], "wps", "wps.exe"),
    (["wps spreadsheets", "wps spreadsheet", "wps excel", "spreadsheets"], "et", "et.exe"),
    (["wps presentation", "wps presentations", "wps ppt", "presentation"], "wpp", "wpp.exe"),
]
APPS: dict[str, tuple[str, str]] = {}
for _names, _target, _proc in _APP_LIST:
    for _n in _names:
        APPS[_n] = (_target, _proc)

FALLBACK_URLS = {"whatsapp": "https://web.whatsapp.com", "spotify": "https://open.spotify.com"}

SITES = {
    "youtube": "https://www.youtube.com", "google": "https://www.google.com",
    "gmail": "https://mail.google.com", "facebook": "https://www.facebook.com",
    "instagram": "https://www.instagram.com", "twitter": "https://twitter.com",
    "linkedin": "https://www.linkedin.com", "github": "https://github.com",
    "chatgpt": "https://chatgpt.com", "google drive": "https://drive.google.com",
    "google maps": "https://maps.google.com", "whatsapp web": "https://web.whatsapp.com",
    "insta": "https://www.instagram.com", "fiverr": "https://www.fiverr.com",
    "upwork": "https://www.upwork.com", "freelancer": "https://www.freelancer.com",
    "freelancing": "https://www.upwork.com", "netflix": "https://www.netflix.com",
    "amazon": "https://www.amazon.com", "daraz": "https://www.daraz.pk",
    "x": "https://x.com", "tiktok": "https://www.tiktok.com", "reddit": "https://www.reddit.com",
}

HOME = Path.home()
FOLDERS = {
    "downloads": HOME / "Downloads", "desktop": HOME / "Desktop", "pictures": HOME / "Pictures",
    "music": HOME / "Music", "videos": HOME / "Videos", "documents": HOME / "Documents",
    "aira documents": DOCS_DIR,
}


def _clean(name: str) -> str:
    n = name.lower().strip()
    n = re.sub(r"^(?:the|my|an?)\s+", "", n)
    n = re.sub(r"\s+(?:app|application|program|please)$", "", n)
    return n.strip(" .")


def _startfile(target: str):
    if sys.platform != "win32":
        raise OSError("Windows only")
    os.startfile(target)  # type: ignore[attr-defined]


def _start_menu_search(name: str):
    """Last resort: Win key, type the name, Enter."""
    keyboard.press("win")
    time.sleep(0.7)
    keyboard.type_text(name)
    time.sleep(0.9)
    keyboard.press("enter")


def open_app(name: str, browser: str | None = None) -> tuple[bool, str]:
    key = _clean(name)
    if not key:
        return False, "Which app should I open?"

    pool = list(APPS) + list(SITES) + list(FOLDERS)
    match = key if key in pool else None
    if match is None:
        close = difflib.get_close_matches(key, pool, n=1, cutoff=0.78)
        match = close[0] if close else None

    if match in ("chrome", "google chrome", "edge", "microsoft edge", "firefox"):
        return _browser.launch("chrome" if "chrome" in match else ("firefox" if "firefox" in match else "edge"))
    if match in FOLDERS and match not in APPS:
        _startfile(str(FOLDERS[match]))
        return True, f"Opening your {match} folder."
    if match in SITES and match not in APPS:
        used = _browser.open_url(SITES[match], browser)
        where = f" in {browser.title()}" if browser and used == browser else ""
        return True, f"Opening {match.title()}{where}."
    if match in APPS:
        target, _ = APPS[match]
        if target == "code":
            found = shutil.which("code")
            if found:
                target = found
        try:
            _startfile(target)
            return True, f"Opening {match.title()}."
        except OSError:
            fallback = FALLBACK_URLS.get(match)
            if fallback:
                _browser.open_url(fallback, browser)
                return True, f"{match.title()} is not installed, so I opened it in the browser."
            _start_menu_search(match)          # not on the standard path: let Windows search find it
            return True, f"Searching for {match.title()} in the Start menu."

    if " " not in key and re.search(r"\.[a-z]{2,}$", key):
        _browser.open_url("https://" + key, browser)
        return True, f"Opening {key}."

    _start_menu_search(name)
    return True, f"Searching for {name} in the Start menu."


def open_office(kind: str, ms_first: bool = False) -> tuple[bool, str]:
    """kind: writer | sheet | slides. Tries WPS first, then Microsoft Office."""
    options = {
        "writer": (["wps", "winword"], "WPS Writer", "Word"),
        "sheet": (["et", "excel"], "WPS Spreadsheets", "Excel"),
        "slides": (["wpp", "powerpnt"], "WPS Presentation", "PowerPoint"),
    }[kind]
    order = list(reversed(options[0])) if ms_first else options[0]
    for target in order:
        try:
            _startfile(target)
            return True, f"Opening {options[1] if target in ('wps', 'et', 'wpp') else options[2]}. Say start typing, then click inside the page."
        except OSError:
            continue
    _start_menu_search(options[1])
    return True, f"Searching for {options[1]} in the Start menu."


def close_app(name: str) -> tuple[bool, str]:
    key = _clean(name)
    match = key if key in APPS else None
    if match is None:
        close = difflib.get_close_matches(key, list(APPS), n=1, cutoff=0.78)
        match = close[0] if close else None
    proc = APPS[match][1] if match else (key if key.endswith(".exe") else key.replace(" ", "") + ".exe")
    if not proc:
        return False, f"I can't close {key}."
    result = subprocess.run(["taskkill", "/IM", proc, "/F"], capture_output=True, creationflags=CREATE_NO_WINDOW)
    if result.returncode == 0:
        return True, f"Closed {(match or key).title()}."
    return False, f"I couldn't find {(match or key)} running."
