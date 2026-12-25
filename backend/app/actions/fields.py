"""'Click search bar': finds the text box on whatever app is in front, whatever words it shows.
Order: the real text-box controls (UI Automation) -> a line of text that starts with 'Search...' (OCR)
-> the magnifier icon -> in a browser, the address bar."""
import re
import sys

from . import browser, icons, keyboard, screen
from .window_control import ghost

HINTS = {
    "search": ["search", "find"],
    "message": ["type a message", "message", "write a message"],
    "name": ["name"], "email": ["email", "e-mail"], "password": ["password"],
    "comment": ["add a comment", "comment"], "text": ["type", "text"],
}


def _click_uia(kind: str) -> bool:
    if not icons.uia_available():
        return False
    hints = HINTS.get(kind, [kind])
    try:
        items = icons.uia_items()
    except Exception:
        return False
    boxes = [it for it in items if it["type"] in ("Edit", "ComboBox") and any(h in (it["name"] + " " + it["aid"]).lower() for h in hints)]
    if not boxes:
        boxes = [it for it in items if it["type"] in ("Edit", "ComboBox") and kind == "search"]
    if not boxes:
        return False
    boxes.sort(key=lambda it: (it["y"], it["x"]))
    it = boxes[0]
    with ghost(delay=0.3):
        keyboard.click_at(it["x"] + it["w"] // 2, it["y"] + it["h"] // 2)
    return True


def _click_ocr(kind: str) -> bool:
    """A line that begins with the hint word, e.g. 'Search the web', 'Search or start a new chat', 'Type a message'."""
    hints = HINTS.get(kind, [kind])
    try:
        with ghost():
            data = screen.scan()
            l, t, r, b = keyboard.window_rect()
            candidates = []
            for w in data["words"]:
                line = (w.get("l") or "").lower().strip()
                x, y = data["left"] + w["x"], data["top"] + w["y"]
                if not (l <= x <= r and t <= y <= b):
                    continue
                if any(line.startswith(h) for h in hints) and line.split()[0] == w["t"].lower().strip(".,:"):
                    candidates.append((len(line.split()) < 2, y, x, w))        # lines with more words first (a real box)
            if not candidates:
                return False
            candidates.sort(key=lambda c: (c[0], c[1], c[2]))
            w = candidates[0][3]
            keyboard.click_at(data["left"] + w["x"] + w["w"] // 2, data["top"] + w["y"] + w["h"] // 2)
            return True
    except RuntimeError:
        return False


def click_field(kind: str) -> tuple[bool, str]:
    kind = kind.lower()
    if kind == "address":
        if browser.foreground_browser():
            keyboard.press("ctrl", "l")
            return True, "Clicked the address bar."
        return False, "The address bar is only in a browser. Open Chrome or Edge first."
    if _click_uia(kind):
        return True, f"Clicked the {kind} box."
    if _click_ocr(kind):
        return True, f"Clicked the {kind} box."
    if kind == "search":
        ok, _msg = icons.click_icon("search")                    # the magnifier opens / focuses the box
        if ok:
            return True, "Clicked the search icon."
        if browser.foreground_browser():
            keyboard.press("ctrl", "l")
            return True, "I could not see a search box, so I used the browser's address bar."
    return False, (f"I can't find a {kind} box on this screen. Say 'show numbers' and 'click number', "
                   f"or tell me its text, for example 'click search the web'.")
