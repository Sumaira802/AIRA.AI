"""Understands ICONS, offline, in three layers (no API, no AI service):

 1. Accessible names (Windows UI Automation): most icons carry a hidden name such as "Search" or "Play".
    AIRA knows many ways each icon is called (search = find = magnifier ...) and clicks the best match.
 2. Icons YOU taught: hover the mouse over an icon and say "learn this icon as play". AIRA saves a small
    picture of it and later finds the same picture on screen (template matching with numpy).
 3. Plain words on screen (OCR), as a last try.
If all fail, "show numbers" puts a number on every clickable thing and you say "click number 7"."""
import ctypes
import re
import sys
import time

from ..config import ICONS_DIR
from . import keyboard
from .window_control import ghost

# icon name -> all the names apps use for it
VOCAB = {
    "search": ["search", "find", "magnif", "look up"], "play": ["play", "resume"], "pause": ["pause"],
    "stop": ["stop"], "next": ["next", "skip"], "previous": ["previous", "prev"],
    "close": ["close", "exit", "dismiss", "cancel"], "settings": ["settings", "gear", "preferences", "options", "customize"],
    "menu": ["menu", "hamburger", "more options", "more actions", "navigation", "overflow"],
    "more": ["more", "three dots", "overflow"], "back": ["back", "go back"], "forward": ["forward", "go forward"],
    "home": ["home"], "share": ["share"], "like": ["like", "thumbs up"], "dislike": ["dislike", "thumbs down"],
    "subscribe": ["subscribe"], "download": ["download"], "upload": ["upload"],
    "add": ["add", "new", "create", "plus", "compose"], "delete": ["delete", "remove", "trash", "bin", "discard"],
    "edit": ["edit", "pencil", "rename"], "save": ["save"], "send": ["send"],
    "mic": ["microphone", "mic", "voice search", "dictate", "voice message"], "microphone": ["microphone", "mic", "voice search"],
    "camera": ["camera", "take photo"], "attach": ["attach", "paperclip", "attachment"],
    "emoji": ["emoji", "sticker", "smiley"], "call": ["voice call", "call", "phone"], "video call": ["video call", "video"],
    "refresh": ["refresh", "reload"], "volume": ["volume", "speaker"], "mute": ["mute", "unmute"],
    "fullscreen": ["full screen", "fullscreen", "enter full", "expand"], "minimize": ["minimize"],
    "maximize": ["maximize", "restore"], "notifications": ["notification", "bell"],
    "profile": ["profile", "account", "user", "avatar"], "favorite": ["favorite", "favourite", "star", "bookmark"],
    "filter": ["filter", "sort"], "info": ["info", "details", "about"], "copy": ["copy"], "paste": ["paste"],
    "cut": ["cut"], "undo": ["undo"], "redo": ["redo"], "print": ["print"], "open": ["open"], "folder": ["folder"],
    "bold": ["bold"], "italic": ["italic"], "underline": ["underline"], "strikethrough": ["strikethrough", "strike"],
    "align center": ["center", "align center", "centre", "align centre", "center text", "paragraph center"],
    "align left": ["left", "align left", "align text left", "left align"],
    "align right": ["right", "align right", "align text right", "right align"],
    "justify": ["justify", "align justify", "justified"],
    "indent": ["increase indent", "indent", "indent more"],
    "outdent": ["decrease indent", "outdent", "indent less"],
    "bullets": ["bullets", "bulleted list", "bullet list"],
    "numbering": ["numbering", "numbered list", "number list"],
    "font color": ["font color", "text color", "font colour"],
    "highlight": ["highlight", "text highlight", "highlighter"],
    "clear formatting": ["clear formatting", "clear format"],
    "link": ["link", "hyperlink"], "image": ["image", "picture", "photo", "gallery"],
    "calendar": ["calendar", "date"], "mail": ["mail", "email", "inbox"], "location": ["location", "map", "pin"],
    "lock": ["lock", "private"], "zoom in": ["zoom in"], "zoom out": ["zoom out"],
}

SHORTCUT_FALLBACKS = {
    "align center": ("ctrl", "e"),
    "align left": ("ctrl", "l"),
    "align right": ("ctrl", "r"),
    "justify": ("ctrl", "j"),
    "bold": ("ctrl", "b"),
    "italic": ("ctrl", "i"),
    "underline": ("ctrl", "u"),
}

ACTIONABLE = {"Button", "MenuItem", "TabItem", "Hyperlink", "CheckBox", "RadioButton", "ListItem", "SplitButton",
              "Edit", "ComboBox", "TreeItem", "Image", "Text", "Custom", "MenuBar"}
STRONG_TYPES = {"Button", "MenuItem", "TabItem", "Hyperlink", "CheckBox", "RadioButton", "SplitButton", "ListItem"}


def _key(name: str) -> str:
    n = name.lower().strip()
    n = re.sub(r"\b(?:the|icon|button|symbol|sign|alignment|align|text)\b", " ", n)
    n = re.sub(r"\s+", " ", n).strip()
    aliases = {
        "center": "align center",
        "centre": "align center",
        "left": "align left",
        "right": "align right",
        "increase indent": "indent",
        "decrease indent": "outdent",
        "bullet": "bullets",
        "bulleted list": "bullets",
        "numbered list": "numbering",
    }
    return aliases.get(n, n)


def phrases_for(name: str) -> list[str]:
    key = _key(name)
    if key in VOCAB:
        return VOCAB[key]
    for k, v in VOCAB.items():                       # "magnifier" -> search
        if key in v or any(len(p) > 4 and key.startswith(p) for p in v):
            return v
    return [key] if key else []


# ---------------------------------------------------------------- layer 1: accessible names (UI Automation)
def uia_available() -> bool:
    if sys.platform != "win32":
        return False
    try:
        import pywinauto  # noqa: F401
        return True
    except ImportError:
        return False


def uia_items(budget: float = 2.5, max_nodes: int = 3500) -> list[dict]:
    """Every clickable-looking thing in the window in front: name, type and screen rectangle."""
    from pywinauto import Desktop

    hwnd = ctypes.windll.user32.GetForegroundWindow()
    root = Desktop(backend="uia").window(handle=hwnd).element_info
    queue, items, t0, n = [root], [], time.time(), 0
    while queue and n < max_nodes and time.time() - t0 < budget:
        info = queue.pop(0)
        n += 1
        try:
            name = info.name or ""
            ctype = info.control_type or ""
            rect = info.rectangle
            aid = info.automation_id or ""
            w, h = rect.width(), rect.height()
        except Exception:
            continue
        try:
            if info.element.CurrentIsOffscreen:
                continue
        except Exception:
            pass
        if ctype in ACTIONABLE and 4 < w < 900 and 4 < h < 400:
            items.append({"name": name, "aid": aid, "type": ctype, "x": rect.left, "y": rect.top, "w": w, "h": h})
        try:
            queue.extend(info.children())
        except Exception:
            pass
    return items


def _score(phrases: list[str], item: dict) -> int:
    n, a = item["name"].lower(), item["aid"].lower()
    best = 0
    for ph in phrases:
        if n == ph:
            best = max(best, 4)
        elif re.search(rf"\b{re.escape(ph)}\b", n):
            best = max(best, 3)
        elif len(ph) > 3 and ph in n:
            best = max(best, 2)
        elif len(ph) > 3 and ph in a:
            best = max(best, 2)
    if item["type"] not in STRONG_TYPES and best:
        best -= 1
    return best


def _uia_find(name: str):
    phrases = phrases_for(name)
    if not phrases:
        return None
    for attempt in range(2):                         # browsers fill their tree after the first look
        items = uia_items()
        scored = [(s, it) for it in items if (s := _score(phrases, it)) >= 2]
        if scored:
            scored.sort(key=lambda p: (-p[0], p[1]["y"], p[1]["x"]))
            it = scored[0][1]
            return it["x"] + it["w"] // 2, it["y"] + it["h"] // 2
        if attempt == 0:
            time.sleep(0.5)
    return None


# ---------------------------------------------------------------- layer 2: icons you taught (template matching)
def _gray(img):
    import numpy as np

    return np.asarray(img.convert("L"), dtype=np.float64)


def _box_sums(a, h, w):
    import numpy as np

    c = np.cumsum(np.cumsum(a, axis=0), axis=1)
    c = np.pad(c, ((1, 0), (1, 0)))
    return c[h:, w:] - c[:-h, w:] - c[h:, :-w] + c[:-h, :-w]


def match_template(image, template):
    """Normalized cross-correlation. image, template: 2D float arrays. Returns (score 0..1, x, y of top-left)."""
    import numpy as np

    H, W = image.shape
    h, w = template.shape
    if h > H or w > W:
        return 0.0, 0, 0
    t = template - template.mean()
    t_norm = float(np.sqrt((t * t).sum()))
    if t_norm < 1e-6:
        return 0.0, 0, 0
    fi = np.fft.rfft2(image)
    ft = np.fft.rfft2(t, s=image.shape)
    num = np.fft.irfft2(fi * np.conj(ft), s=image.shape)[: H - h + 1, : W - w + 1]
    n = h * w
    s1 = _box_sums(image, h, w)
    s2 = _box_sums(image * image, h, w)
    var = s2 - s1 * s1 / n
    score = np.where(var > 25.0, num / (np.sqrt(np.maximum(var, 1e-9)) * t_norm), 0.0)
    idx = int(np.argmax(score))
    y, x = divmod(idx, score.shape[1])
    return float(score[y, x]), x, y


def saved_icons() -> dict[str, list]:
    out: dict[str, list] = {}
    for f in sorted(ICONS_DIR.glob("*.png")):
        out.setdefault(f.stem.split("__")[0], []).append(f)
    return out


def _template_find(name: str):
    from PIL import Image, ImageGrab

    files = saved_icons().get(_key(name), [])
    if not files:
        return None
    l, t, r, b = keyboard.window_rect()
    with ghost(delay=0.35):
        shot = ImageGrab.grab(bbox=(l, t, r, b))
    img = _gray(shot)
    best = (0.0, 0, 0, None)
    for f in files:
        tpl = _gray(Image.open(f))
        score, x, y = match_template(img, tpl)
        if score > best[0]:
            best = (score, x, y, tpl)
    if best[0] >= 0.80:
        th, tw = best[3].shape
        return l + best[1] + tw // 2, t + best[2] + th // 2
    return None


def learn(name: str, seconds: int = 7) -> tuple[bool, str]:
    """You hold the mouse on the icon's middle; AIRA keeps a small picture of it under this name."""
    from PIL import ImageGrab

    from ..voice import tts

    key = _key(name)
    if not key:
        return False, "What should I call this icon?"
    tts.speak(f"Hold the mouse on the middle of the {key} icon. I will remember it in {seconds} seconds.")
    time.sleep(seconds + 1)
    x, y = keyboard.cursor_pos()
    half = 28
    shot = ImageGrab.grab(bbox=(x - half, y - half, x + half, y + half))
    existing = saved_icons().get(key, [])
    if len(existing) >= 6:
        existing[0].unlink()
        existing = existing[1:]
    shot.save(ICONS_DIR / f"{key}__{int(time.time())}.png")
    return True, f"Saved. Now you can say: click {key} icon."


def _is_office_window() -> bool:
    title = keyboard.foreground_title().lower()
    return any(k in title for k in ("wps", "word", "writer", "document"))


# ---------------------------------------------------------------- put it together
def click_icon(name: str, button: str = "left", double: bool = False) -> tuple[bool, str]:
    key = _key(name)
    # 1) accessible name
    if uia_available():
        try:
            spot = _uia_find(key)
        except Exception:
            spot = None
        if spot:
            with ghost(delay=0.3):
                keyboard.click_at(spot[0], spot[1], button, double)
            return True, f"Clicked the {key} icon."
    # 2) an icon you taught
    try:
        spot = _template_find(key)
    except Exception:
        spot = None
    if spot:
        keyboard.click_at(spot[0], spot[1], button, double)
        return True, f"Clicked the {key} icon."
    # 3) words on the screen
    from . import screen

    ok, msg = screen.click_text(key, button, double, icon_fallback=False)
    if ok:
        return True, msg
    # 4) shortcut fallback in WPS / Word
    if button == "left" and not double and key in SHORTCUT_FALLBACKS and _is_office_window():
        keys = SHORTCUT_FALLBACKS[key]
        keyboard.press(*keys)
        return True, f"Applied {key} using {'+'.join(keys).upper()}."
    return False, (f"I can't find the {key} icon. Say 'show numbers' and then 'click number' with the number, "
                   f"or hold the mouse on it and say 'learn this icon as {key}'.")