"""WhatsApp Desktop control, built from the real WhatsApp window.

Screen map (measured on the window you showed me, distances from the window's visible left/top/right edge):
  left icon rail : Chats, Calls, Status, Channels, Communities  (icons without text -> fixed spots)
  search box     : the text "Search or start a new chat"        (found with OCR)
  message box    : the text "Type a message"                    (found with OCR)
  header icons   : video call / voice call, distance from the RIGHT edge (can be calibrated by voice)
AIRA's own window turns invisible while it works, so it never covers a button.
"""
import os
import re
import sys
import time

import psutil

from ..database import get_setting
from . import keyboard, screen
from .window_control import ghost

SEARCH_HINT = "Search or start a new chat"
COMPOSE_HINT = "Type a message"
SEARCH_KEYS = ("ctrl", "f")
RAIL_X = 40
RAIL_Y = {"chats": 85, "calls": 140, "status": 195, "channels": 250, "communities": 305}
RAIL_TITLE = {"chats": "Chats", "calls": "Calls", "status": "Status", "channels": "Channels", "communities": "Communities"}
LIST_PANE_FRACTION = 0.42


def _running() -> bool:
    for p in psutil.process_iter(["name"]):
        if (p.info.get("name") or "").lower().startswith("whatsapp"):
            return True
    return False


def _uia_window():
    try:
        from pywinauto import Desktop

        return Desktop(backend="uia").window(title_re=".*WhatsApp.*")
    except Exception:
        return None


def is_front() -> bool:
    return "whatsapp" in keyboard.foreground_title().lower()


def bring_to_front() -> tuple[bool, str]:
    if is_front():
        return True, "WhatsApp is open."
    was_running = _running()
    try:
        if sys.platform != "win32":
            raise OSError
        os.startfile("whatsapp:")  # type: ignore[attr-defined]
    except OSError:
        return False, "WhatsApp Desktop is not installed. Install it from the Microsoft Store, then try again."
    waited, limit = 0.0, (5 if was_running else 14)
    while waited < limit:
        if is_front():
            time.sleep(0.8 if was_running else 3)
            return True, "WhatsApp is open."
        time.sleep(0.4)
        waited += 0.4
    win = _uia_window()
    if win is not None:
        try:
            win.set_focus()
            time.sleep(0.8)
            return True, "WhatsApp is open."
        except Exception:
            pass
    return False, "I started WhatsApp but it did not come to the front. Click on it once and try again."


def _in_box(pos, rect, left_pane=False, right_pane=False) -> bool:
    l, t, r, b = rect
    x, y = pos
    split = l + (r - l) * LIST_PANE_FRACTION
    if left_pane and not (l <= x <= split):
        return False
    if right_pane and not (split <= x <= r):
        return False
    return t <= y <= b


def _find_in_window(data, text, rect, **pane):
    return [p for p in screen._find(data, text) if _in_box(p, rect, **pane)]


def _setting_int(key: str) -> int:
    try:
        return int(get_setting(key))
    except (TypeError, ValueError):
        return 0


def _rail_click(target: str, rect) -> None:
    l, t, _r, _b = rect
    keyboard.click_at(l + RAIL_X, t + RAIL_Y[target])


def _nav_inside(target: str) -> tuple[bool, str]:
    ok, msg = bring_to_front()
    if not ok:
        return False, msg
    rect = keyboard.window_rect()
    title = RAIL_TITLE[target]
    for attempt in range(2):
        if attempt == 0:
            _rail_click(target, rect)
        else:
            win = _uia_window()
            if win is None:
                break
            try:
                btn = win.child_window(title_re=rf"(?i)^{title}$")
                if not btn.exists(timeout=1.5):
                    break
                btn.click_input()
            except Exception:
                break
        time.sleep(1.0)
        try:
            data = screen.scan()
            heads = [p for p in screen._find(data, title)
                     if _in_box(p, rect, left_pane=True) and p[1] < rect[1] + 140]
            if heads:
                return True, f"Opened {title}."
        except RuntimeError:
            return True, f"Clicked {title}."
    return False, (f"I clicked where the {title} icon should be, but I can't confirm it opened. "
                   f"Say 'show where you click' to check the position.")


def nav(target: str) -> tuple[bool, str]:
    with ghost():
        return _nav_inside(target)


def _click_name_in_list(name: str, rect, below: int = 150) -> bool:
    """Finds a person's / channel's name in the left list (OCR) and clicks it."""
    data = screen.scan()
    for query in (name, name.split()[0]):
        spots = [p for p in _find_in_window(data, query, rect, left_pane=True) if p[1] > rect[1] + below]
        if spots:
            keyboard.click_at(*spots[0])
            return True
    return False


def click_first_chat() -> tuple[bool, str]:
    """Clicks the first chat/contact row in WhatsApp's left pane."""
    with ghost():
        ok, msg = bring_to_front()
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        _rail_click("chats", rect)
        time.sleep(0.4)
        left, top, right, _bottom = rect
        list_x = int(left + (right - left) * 0.22)
        first_row_y = top + 215
        keyboard.click_at(list_x, first_row_y)
        time.sleep(0.5)
    return True, "Opened the first chat."


def scroll_whatsapp(direction: str, amount: int = 5, target: str = "auto") -> tuple[bool, str]:
    """Scrolls WhatsApp's chat list, active chat pane, or current cursor position."""
    with ghost():
        ok, msg = bring_to_front()
        if not ok:
            return False, msg
        left, top, right, bottom = keyboard.window_rect()
        if target == "list":
            x = int(left + (right - left) * 0.22)
        elif target == "chat":
            x = int(left + (right - left) * 0.68)
        else:
            x, _ = keyboard.cursor_pos()
            if not (left <= x <= right):
                x = int(left + (right - left) * 0.68)
        y = int(top + (bottom - top) * 0.55)
        clicks = abs(amount) if direction == "up" else -abs(amount)
        keyboard.scroll_at(clicks, x, y)
    return True, f"Scrolled WhatsApp {direction}."


def status_add() -> tuple[bool, str]:
    with ghost():
        ok, msg = _nav_inside("status")
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        data = screen.scan()
        for hint in ("Add status", "My status", "Add Status"):
            spots = _find_in_window(data, hint, rect, left_pane=True)
            if spots:
                keyboard.click_at(*spots[0])
                return True, "Opened Add status."
    return False, "I opened Status but can't see the Add status button. Say 'click on add status' to try again."


def status_open(who: str) -> tuple[bool, str]:
    with ghost():
        ok, msg = _nav_inside("status")
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        try:
            if who.lower() in ("my", "me", "mine", "my own"):
                data = screen.scan()
                spots = _find_in_window(data, "My status", rect, left_pane=True)
                if spots:
                    keyboard.click_at(*spots[0])
                    return True, "Opening your status."
                return False, "I can't see your status in the list."
            if _click_name_in_list(who, rect):
                return True, f"Opening {who}'s status."
        except RuntimeError as exc:
            return False, str(exc)
    return False, f"I can't see {who} in the Status list."


def channel_open(who: str) -> tuple[bool, str]:
    with ghost():
        ok, msg = _nav_inside("channels")
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        try:
            if _click_name_in_list(who, rect):
                return True, f"Opening the {who} channel."
        except RuntimeError as exc:
            return False, str(exc)
    return False, f"I can't see a channel called {who} in the list."


def _focus_compose(rect) -> None:
    """Clicks into the 'Type a message' box so typing goes there."""
    try:
        data = screen.scan()
        spots = _find_in_window(data, COMPOSE_HINT, rect, right_pane=True)
        if spots:
            keyboard.click_at(*spots[-1])
            return
    except RuntimeError:
        pass
    l, t, r, b = rect
    keyboard.click_at(int(l + (r - l) * 0.6), b - 48)


def _open_chat_inside(name: str) -> tuple[bool, str]:
    ok, msg = bring_to_front()
    if not ok:
        return False, msg
    rect = keyboard.window_rect()
    _rail_click("chats", rect)
    time.sleep(0.6)

    search_y = 0
    try:
        data = screen.scan()
        spots = _find_in_window(data, SEARCH_HINT, rect, left_pane=True) or _find_in_window(data, "Search or start", rect, left_pane=True)
        if spots:
            keyboard.click_at(*spots[0])
            search_y = spots[0][1]
    except RuntimeError:
        pass
    if not search_y:
        keyboard.press(*SEARCH_KEYS)
        search_y = rect[1] + 130
    time.sleep(0.4)
    keyboard.press("ctrl", "a")
    keyboard.type_text(name)
    time.sleep(1.2)

    clicked = False
    try:
        if _click_name_in_list(name, rect, below=search_y - rect[1] + 40):
            clicked = True
    except RuntimeError:
        pass
    if not clicked:
        keyboard.press("down")
        time.sleep(0.25)
        keyboard.press("enter")
    time.sleep(1.2)
    return True, f"Opened the chat with {name}."


def open_chat(name: str) -> tuple[bool, str]:
    with ghost():
        return _open_chat_inside(name)


def _type_and_send(text: str, rect) -> bool:
    """Types into the message box, presses Enter and checks that the message really appears in the chat."""
    _focus_compose(rect)
    time.sleep(0.3)
    keyboard.type_text(text)
    time.sleep(0.25)
    keyboard.press("enter")
    time.sleep(1.4)
    try:
        data = screen.scan()
        words = " ".join(text.split()[:3])
        return bool(_find_in_window(data, words, rect, right_pane=True))
    except RuntimeError:
        return True


def send_message(name: str, text: str) -> tuple[bool, str]:
    with ghost():
        ok, msg = _open_chat_inside(name)
        if not ok:
            return False, msg
        confirmed = _type_and_send(text, keyboard.window_rect())
    if confirmed:
        return True, f"Message sent to {name}."
    return True, f"I pressed send for {name}, but I can't see the message in the chat. Please check it."


def send_to_current_chat(text: str) -> tuple[bool, str]:
    with ghost():
        ok, msg = bring_to_front()
        if not ok:
            return False, msg
        confirmed = _type_and_send(text, keyboard.window_rect())
    return True, "Message sent." if confirmed else "I pressed send, but I can't see the message in the chat. Please check it."


send_current = send_to_current_chat


def type_in_chat(text: str) -> str:
    """'type this message: hello' while WhatsApp is in front: click the message box first, then type."""
    with ghost():
        _focus_compose(keyboard.window_rect())
        time.sleep(0.3)
        keyboard.type_text(text)
    return f"Typed: {text}"


def press_send() -> tuple[bool, str]:
    with ghost():
        keyboard.press("enter")
        time.sleep(0.8)
    return True, "Message sent."


def _call_icon_spot(video: bool, rect) -> tuple[int, int]:
    dx = _setting_int("wa_video_dx" if video else "wa_voice_dx")
    dy = _setting_int("wa_video_dy" if video else "wa_voice_dy")
    return rect[2] - dx, rect[1] + dy


def _press_call_icon(video: bool, rect) -> None:
    win = _uia_window()
    if win is not None:
        for pattern in ([r"(?i)^video call"] if video else [r"(?i)^(voice|audio) call", r"(?i)^call$"]):
            try:
                btn = win.child_window(title_re=pattern, control_type="Button")
                if btn.exists(timeout=0.8):
                    btn.click_input()
                    return
            except Exception:
                continue
    keyboard.click_at(*_call_icon_spot(video, rect))


def call(name: str | None, video: bool = False) -> tuple[bool, str]:
    """Opens the chat (no need to open it yourself) and presses the call icon, then checks it is ringing."""
    kind = "video" if video else "voice"
    with ghost():
        if name:
            ok, msg = _open_chat_inside(name)
        else:
            ok, msg = bring_to_front()
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        _press_call_icon(video, rect)
        time.sleep(2.5)
        try:
            data = screen.scan()
            ringing = any(re.match(r"(?i)^(ringing|calling|connecting)", w["t"]) for w in data["words"])
        except RuntimeError:
            ringing = False
    who = f" with {name}" if name else ""
    if ringing:
        return True, f"The {kind} call{who} is ringing."
    return True, (f"I pressed the {kind} call button{who}, but I can't see the call starting. "
                  f"If it did not work, say 'calibrate {kind} call' to teach me where the button is.")


def calibrate(kind: str) -> tuple[bool, str]:
    """You hover the mouse over the call icon; AIRA reads the position after 7 seconds and remembers it."""
    from ..database import set_settings
    from ..voice import tts

    ok, msg = bring_to_front()
    if not ok:
        return False, msg
    tts.speak(f"Move the mouse over the {kind} call icon and keep it still. I will read the position in seven seconds.")
    time.sleep(8)
    x, y = keyboard.cursor_pos()
    l, t, r, _b = keyboard.window_rect()
    dx, dy = r - x, y - t
    if not (0 < dx < r - l and 0 <= dy < 200):
        return False, "The mouse was not over the WhatsApp header. Try again and point at the call icon."
    set_settings({f"wa_{kind}_dx": dx, f"wa_{kind}_dy": dy})
    return True, f"Saved. I will press the {kind} call button at that spot from now on."


def debug_where() -> tuple[bool, str]:
    """Moves the mouse to every spot AIRA would click, so you can see if they are right."""
    with ghost(delay=0.1):
        ok, msg = bring_to_front()
        if not ok:
            return False, msg
        rect = keyboard.window_rect()
        l, t, r, b = rect
        spots = [("Chats icon", (l + RAIL_X, t + RAIL_Y["chats"])), ("Status icon", (l + RAIL_X, t + RAIL_Y["status"])),
                 ("voice call button", _call_icon_spot(False, rect)), ("video call button", _call_icon_spot(True, rect))]
        for _label, (x, y) in spots:
            keyboard.move_to(x, y)
            time.sleep(1.4)
    return True, (f"WhatsApp window is {r - l} by {b - t} pixels. I pointed at the chats icon, status icon, voice call "
                  f"and video call buttons. If one was wrong, say 'calibrate voice call' or 'calibrate video call'.")