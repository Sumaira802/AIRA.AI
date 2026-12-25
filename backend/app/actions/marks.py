"""'Show numbers': puts a number on every clickable thing, then 'click number 7' presses it."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path

from . import icons, keyboard, screen
from .window_control import ghost

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
_marks: list[dict] = []
_proc = None


def hide() -> None:
    global _proc
    if _proc is not None and _proc.poll() is None:
        _proc.terminate()
    _proc = None


def _collect() -> list[dict]:
    items: list[dict] = []
    if icons.uia_available():
        try:
            items = [it for it in icons.uia_items() if it["type"] in icons.STRONG_TYPES or it["name"]]
        except Exception:
            items = []
    if len(items) < 5:                                   # app with no accessible names: use the words on screen
        data = screen.scan()
        items += [{"name": w["t"], "x": data["left"] + w["x"], "y": data["top"] + w["y"], "w": w["w"], "h": w["h"]}
                  for w in data["words"]]
    seen, unique = set(), []
    for it in sorted(items, key=lambda i: (i["y"] // 12, i["x"])):
        k = (it["x"] // 6, it["y"] // 6)
        if k not in seen:
            seen.add(k)
            unique.append(it)
    return unique[:90]


def show(seconds: int = 40) -> tuple[bool, str]:
    global _marks, _proc
    hide()
    with ghost():
        try:
            _marks = _collect()
        except RuntimeError as exc:
            return False, str(exc)
    if not _marks:
        return False, "I couldn't find anything to number on this screen."
    path = Path(tempfile.gettempdir()) / "aira_marks.json"
    path.write_text(json.dumps(_marks), encoding="utf-8")
    overlay = Path(__file__).with_name("overlay.py")
    _proc = subprocess.Popen([sys.executable, str(overlay), str(path), str(seconds)], creationflags=CREATE_NO_WINDOW)
    return True, f"I numbered {len(_marks)} items. Say 'click number' and the number, for example click number 7."


def click(n: int, button: str = "left", double: bool = False) -> tuple[bool, str]:
    if not _marks:
        return False, "There are no numbers on the screen. Say 'show numbers' first."
    if not 1 <= n <= len(_marks):
        return False, f"Pick a number between 1 and {len(_marks)}."
    it = _marks[n - 1]
    hide()
    with ghost(delay=0.3):
        keyboard.click_at(it["x"] + it["w"] // 2, it["y"] + it["h"] // 2, button, double)
    return True, f"Clicked number {n}."
