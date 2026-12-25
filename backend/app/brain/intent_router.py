import os
import re
import threading
import time
from urllib.parse import quote
from datetime import datetime, timedelta

from .. import database
from ..actions import (apps, browser, document, fields, icons, keyboard, knowledge, marks, media, power, screen, system_info,
                       system_settings, uia, whatsapp, youtube)
from .. import languages, scheduler
from ..state import state
from ..voice import tts
from ..ws.manager import emit_state, hub
from ..study import assignment as study_assignment
from ..study import teacher as study_teacher
from . import llm, rules

_lock = threading.RLock()

YES_RE = re.compile(
    r"(?:yes|yeah|yep|yup|sure|ok|okay|confirm|do it|go ahead|send it|send|proceed|haan|han|ji|جی|ہاں)(?: please)?"
)
NO_RE = re.compile(r"(?:no|nope|nah|cancel|stop|don't|do not|never mind|nevermind|nahi|نہیں)(?: please| thanks| thank you)?")
QUESTION_RE = re.compile(r"^(?:what|who|when|where|why|how|which|tell me|explain|define)\b", re.I)

HELP = (
    "I can open and close apps, search people inside WhatsApp, message and call them, play songs on YouTube, "
    "control volume, brightness and Windows settings, work in WPS Word Excel and PowerPoint by typing for you, "
    "read the screen and click things you name, and move the mouse. Open the Commands tab for examples."
)


def _record(role: str, text: str, source: str):
    msg_id, when = database.add_chat(role, text, source)
    hub.emit({"type": "message", "id": msg_id, "role": role, "text": text, "source": source, "time": when})


def _clean(text: str) -> str:
    return rules.normalize(text).lower()


def handle(text: str, source: str = "text") -> dict:
    text = (text or "").strip()
    if not text:
        return {"reply": "", "ok": False, "action": "none"}
    with _lock:
        state.busy = True
        emit_state()
        try:
            _record("user", text, source)
            reply, ok, action, speak = _process(text)
        except ValueError as exc:
            reply, ok, action, speak = str(exc), False, "need_info", True
        except Exception as exc:
            reply, ok, action, speak = f"Something went wrong: {exc}", False, "error", True
        finally:
            state.busy = False
            emit_state()
        _record("assistant", reply, source)
        database.add_log(text, action, "ok" if ok else "failed", reply, source)
        if speak and database.get_setting("speak_replies"):
            tts.speak(reply)
        return {"reply": reply, "ok": ok, "action": action}


def _process(text: str):
    if (study_teacher.is_running() or study_assignment.is_running()) and re.fullmatch(
            r"(?:stop|stop it|stop this|cancel|enough|wait|ruko|band karo|bas)(?: please)?", _clean(text)):
        study_teacher.stop()
        study_assignment.stop()
        return "Okay, I stopped.", True, "stop_teaching", True
    if state.dictation is not None:
        return _dictation(text)
    if state.typing:
        return _typing(text)
    if state.pending is not None:
        result = _pending(text)
        if result is not None:
            return result
    ctx = _context_intent(text)
    if ctx is not None:
        return _execute(ctx)
    pieces = rules.split_chain(text)
    if len(pieces) > 1:
        return _run_chain(pieces)
    intent = rules.parse(text)
    if intent is None:
        return _fallback(text)
    return _execute(intent)


_last_yt: str | None = None

_AFTER = {"open_app": 1.8, "office_new": 3.5, "settings_page": 1.2, "file_menu": 0.6, "click_text": 0.6, "select_text": 0.5,
          "click_field": 0.4, "save_as": 1.0, "keys": 0.5, "close_app": 1.0, "type": 0.4}


def _context_intent(text: str):
    if state.context() != "whatsapp":
        return None
    m = re.match(r"^(?:search|find|look for|search for)\s+(?:for\s+)?(?P<who>.+)$", rules.normalize(text), re.I)
    if m:
        who = m.group("who").strip()
        if not re.search(r"\b(?:google|youtube|web|internet|online|spotify|song|video|settings)\b|\s(?:on|in)\s", who, re.I):
            return {"action": "whatsapp_open", "who": who}
    return None


def _run_chain(pieces: list[str]):
    intents = []
    for piece in pieces:
        it = _context_intent(piece) or rules.parse(piece)
        if it is None:
            return f"I didn't understand \"{piece}\", so I stopped there.", False, "chain", True
        intents.append(it)

    merged = []
    for idx, it in enumerate(intents):
        nxt = intents[idx + 1] if idx + 1 < len(intents) else None
        if it["action"] == "file_menu" and nxt and nxt["action"] == "save_as":
            continue
        if it["action"] == "save_as" and not it.get("name") and nxt and nxt["action"] == "save_as" and nxt.get("name"):
            continue
        if (it["action"] == "open_app" and it["app"].lower().strip() == "youtube" and nxt
                and nxt["action"] in ("youtube_play", "youtube_search", "youtube_search_enter")):
            if it.get("browser") and not nxt.get("browser"):
                nxt["browser"] = it["browser"]
            continue
        merged.append(it)

    replies, ok_all = [], True
    for idx, it in enumerate(merged):
        reply, ok, _action, _speak = _execute(it)
        replies.append(reply)
        if not ok:
            ok_all = False
            break
        if state.pending is not None:
            break
        if idx < len(merged) - 1:
            time.sleep(_AFTER.get(it["action"], 0.5))
    return " ".join(replies), ok_all, "chain", True


def _ensure_target():
    if "aira.ai" in keyboard.foreground_title().lower():
        keyboard.press("alt", "tab")
        time.sleep(0.5)


def _pending(text: str):
    p = state.pending
    t = _clean(text)
    state.pending = None
    if p["type"] == "confirm":
        if YES_RE.fullmatch(t):
            return _execute(dict(p["intent"], confirmed=True))
        if NO_RE.fullmatch(t):
            return "Okay, cancelled.", True, "cancel", True
        return None
    if p["type"] == "await_filename":
        if NO_RE.fullmatch(t):
            return "Okay, cancelled.", True, "cancel", True
        return _execute({"action": "save_as", "name": text.strip(" .\"'")})
    if p["type"] == "await_message":
        if NO_RE.fullmatch(t):
            return "Okay, cancelled.", True, "cancel", True
        return _execute({"action": "whatsapp_message", "who": p["who"], "msg": text.strip()})
    return None


def _ask_confirm(intent: dict, question: str):
    state.pending = {"type": "confirm", "intent": intent}
    return question + " Say yes or no.", True, "confirm", True


def _dictation(text: str):
    t = _clean(text)
    session = state.dictation
    if re.fullmatch(r"(?:save|finish|end|stop|complete)(?: the)?(?: document| dictation| doc| it)?|done|that'?s it|i'?m done", t):
        path = document.save(session)
        state.dictation = None
        emit_state()
        try:
            document.open_path(path)
        except Exception:
            pass
        return f"Saved {path.name} in Documents/AIRA.", True, "doc_save", True
    if re.fullmatch(r"(?:cancel|discard|delete)(?: the)?(?: document| dictation| doc)?", t):
        state.dictation = None
        emit_state()
        return "Document discarded.", True, "doc_cancel", True
    if re.fullmatch(r"new paragraph|next paragraph|new line", t):
        session.new_paragraph()
        return "New paragraph.", True, "doc_text", False
    m = re.match(r"^(?:heading|title)\s*:?\s+(.+)$", rules.normalize(text), re.I)
    if m:
        session.add_heading(m.group(1).strip())
        return f"Heading added: {m.group(1).strip()}", True, "doc_text", False
    m = re.match(r"^(?:bullet point|bullet|bullets)\s*:?\s+(.+)$", rules.normalize(text), re.I)
    if m:
        session.add_bullet(m.group(1).strip())
        return f"Bullet added: {m.group(1).strip()}", True, "doc_text", False
    session.add_text(text.strip())
    return "Added.", True, "doc_text", False


def _in_aira_window() -> bool:
    return "aira.ai" in keyboard.foreground_title().lower()


def _typing(text: str):
    t = _clean(text)
    if re.fullmatch(r"(?:stop|end|exit|disable)\s+typing(?:\s+mode)?|stop dictation|typing mode off|done typing", t):
        state.typing = False
        emit_state()
        return "Typing mode off.", True, "typing_stop", True
    if t in ("new line", "next line"):
        keyboard.press("enter")
        return "New line.", True, "typing", False
    if t in ("new paragraph", "next paragraph"):
        keyboard.press("enter")
        keyboard.press("enter")
        return "New paragraph.", True, "typing", False
    intent = rules.parse(text)
    if intent and intent["action"] in ("keys", "scroll", "click", "click_text", "select_text", "click_icon", "click_mark", "format", "select", "save_as", "file_menu"):
        return _execute(intent)
    if _in_aira_window():
        return "Click inside your document first, then keep talking.", False, "typing", True
    keyboard.type_text(text.strip() + " ")
    return "Typed.", True, "typing", False


def _fallback(text: str):
    answer = llm.ask(text)
    if answer:
        return answer, True, "chat", True
    if QUESTION_RE.match(text.strip()):
        browser.google(text.strip())
        return f"I searched Google for: {text.strip()}", True, "google", True
    return "Sorry, I did not understand that. " + "Say 'help' to hear what I can do.", False, "unknown", True


def _execute(i: dict):
    action = i["action"]
    fn = _HANDLERS.get(action)
    if fn is None:
        return "I can't do that yet.", False, action, True
    reply, ok = fn(i)
    speak = action not in ("type",)
    return reply, ok, action, speak


def _volume(i):
    mode, amount = i["mode"], i.get("amount") or 10
    if mode == "mute":
        media.toggle_mute()
        return "Toggled mute.", True
    if mode == "set":
        media.set_volume(amount)
        return f"Volume set to about {max(0, min(100, amount))} percent.", True
    media.volume_change(amount, up=(mode == "up"))
    return f"Volume {'up' if mode == 'up' else 'down'} by about {amount} percent.", True


def _brightness(i):
    mode, amount = i["mode"], i.get("amount") or 20
    if mode == "set":
        ok = media.set_brightness(amount)
        return (f"Brightness set to {amount} percent.", True) if ok else ("I couldn't change the brightness on this display.", False)
    current = media.get_brightness()
    if current is None:
        return "I couldn't read the brightness. This works on laptop screens.", False
    target = current + amount if mode == "up" else current - amount
    target = max(0, min(100, target))
    ok = media.set_brightness(target)
    return (f"Brightness is now {target} percent.", True) if ok else ("I couldn't change the brightness.", False)


def _battery(_i):
    m = system_info.get_metrics()
    pct = m["battery_percent"]
    if pct is None:
        return "This computer doesn't report a battery.", False
    if m["battery_plugged"]:
        return f"Battery is at {pct} percent and charging.", True
    mins = m["battery_minutes"]
    left = f" About {mins // 60} hours {mins % 60} minutes left." if mins else ""
    return f"Battery is at {pct} percent and not charging.{left}", True


def _system(_i):
    m = system_info.get_metrics()
    return (
        f"CPU is at {round(m['cpu_percent'])} percent. RAM is {m['ram_used_gb']} of {m['ram_total_gb']} GB used. "
        f"Disk is {round(m['disk_percent'])} percent full.",
        True,
    )


def _time(_i):
    return "It's " + datetime.now().strftime("%I:%M %p").lstrip("0") + ".", True


def _date(_i):
    return "Today is " + datetime.now().strftime("%A, %d %B %Y") + ".", True


def _screenshot(_i):
    power.screenshot()
    return "Screenshot saved in Pictures, Screenshots.", True


def _lock_pc(_i):
    power.lock()
    return "Locking the computer.", True


def _shutdown(i):
    if not i.get("confirmed"):
        return _ask_confirm_tuple(i, "Shut down the computer in 20 seconds?")
    power.shutdown(20)
    return "Shutting down in 20 seconds. Say cancel shutdown to stop it.", True


def _restart(i):
    if not i.get("confirmed"):
        return _ask_confirm_tuple(i, "Restart the computer in 20 seconds?")
    power.restart(20)
    return "Restarting in 20 seconds. Say cancel shutdown to stop it.", True


def _cancel_shutdown(_i):
    return ("Shutdown cancelled.", True) if power.cancel_shutdown() else ("No shutdown was scheduled.", False)


def _ask_confirm_tuple(intent, question):
    reply, ok, _a, _s = _ask_confirm(intent, question)
    return reply, ok


def _media(i):
    media.media_key(i["key"])
    return "Done.", True


def _stop_listening(_i):
    from ..voice.service import voice

    threading.Timer(0.5, voice.stop_listening).start()
    return "Okay, I stopped listening. Tap the mic to start again.", True


def _swap(result):
    ok, message = result
    return message, ok


def _open_app(i):
    app = i["app"].lower().strip()
    state.set_context("whatsapp" if app == "whatsapp" else None)
    return _swap(apps.open_app(i["app"], i.get("browser")))


def _close_app(i):
    state.set_context(None)
    return _swap(apps.close_app(i["app"]))


def _office_new(i):
    state.set_context(None)
    return _swap(apps.open_office(i["kind"], i.get("ms_first", False)))


def _open_edge(_i):
    state.set_context(None)
    return _swap(browser.focus_or_open_edge())


def _open_youtube(i):
    state.set_context(None)
    return _swap(youtube.open_youtube(i.get("browser") or "edge"))


def _youtube_search_enter(i):
    global _last_yt
    _last_yt = i["q"]
    return _swap(youtube.search_and_enter(i["q"], i.get("browser") or "edge"))


def _youtube_first_video(_i):
    return _swap(youtube.open_first_video())


def _browser_search(i):
    return _swap(browser.search_query(i["q"], i.get("browser") or "edge"))


def _browser_first_link(_i):
    return _swap(browser.click_first_result(prefer_youtube=False))


def _browser_nav(i):
    return _swap(browser.browser_nav(i["mode"]))


def _wa_first_chat(_i):
    state.set_context("whatsapp")
    return _swap(whatsapp.click_first_chat())


def _youtube_play(i):
    global _last_yt
    q = i.get("q") or _last_yt
    if not q:
        return "Which song should I play? Say, for example, play Tum Hi Ho on YouTube.", False
    _last_yt = q
    return _swap(youtube.play(q, i.get("browser"), i.get("n", 1)))


def _youtube_search(i):
    global _last_yt
    _last_yt = i["q"]
    browser.youtube_results(i["q"], i.get("browser"))
    return f"Showing YouTube results for {i['q']}.", True


def _google(i):
    global _last_yt
    if browser.foreground_is_youtube():
        _last_yt = i["q"]
        browser.youtube_results(i["q"], i.get("browser"))
        return f"Searching YouTube for {i['q']}.", True
    browser.google(i["q"], i.get("browser"))
    return f"Searching Google for {i['q']}.", True


def _spotify_play(i):
    q = i["q"]
    try:
        os.startfile("spotify:search:" + quote(q))  # type: ignore[attr-defined]
        return f"Opened Spotify and searched for {q}. Say \"click on\" and the song name to pick it.", True
    except (OSError, AttributeError):
        browser.open_url("https://open.spotify.com/search/" + quote(q))
        return f"Spotify is not installed, so I opened the Spotify website search for {q}.", True


PRONOUNS = {"him", "her", "them", "that person", "same person", "that guy", "that girl"}


def _wa_name(who):
    if not who:
        return None
    if who.strip().lower() in PRONOUNS:
        if state.last_contact:
            return state.last_contact
        raise ValueError("Who do you mean? Say the name once, for example: message Ali saying hello.")
    c = database.find_contact(who, fuzzy=True, cutoff=0.72)
    name = c["name"] if c else who.strip()
    state.last_contact = name
    return name


def _wa_target(i):
    name = _wa_name(i.get("who"))
    if name is None and not whatsapp.is_front() and state.last_contact:
        return state.last_contact
    return name


def _wa_open(i):
    state.set_context("whatsapp")
    return _swap(whatsapp.open_chat(_wa_name(i["who"])))


def _wa_message(i):
    name = _wa_target(i)
    if database.get_setting("confirm_messages") and not i.get("confirmed"):
        return _ask_confirm_tuple(i, f"Send \"{i['msg']}\" to {name or 'this chat'} on WhatsApp?")
    state.set_context("whatsapp")
    if name:
        return _swap(whatsapp.send_message(name, i["msg"]))
    return _swap(whatsapp.send_current(i["msg"]))


def _wa_compose(i):
    name = _wa_target(i)
    state.pending = {"type": "await_message", "who": name}
    return (f"What should I say to {name}?" if name else "What should I say?"), True


def _wa_call(i):
    name = _wa_target(i)
    kind = "video" if i.get("video") else "voice"
    if database.get_setting("confirm_messages") and not i.get("confirmed"):
        return _ask_confirm_tuple(i, f"Start a WhatsApp {kind} call with {name or 'this chat'}?")
    state.set_context("whatsapp")
    return _swap(whatsapp.call(name, video=bool(i.get("video"))))


def _tt_add(i):
    if not i.get("time"):
        return f"Please say the time with am or pm, for example: remind me at 5 pm to {i['what'] or 'study'}.", False
    if not i["what"]:
        return "What should I remind you about?", False
    now = datetime.now()
    entry = {"time": i["time"], "title": i["what"][:80], "description": "", "voice": True, "enabled": True}
    if i["daily"]:
        entry.update(days=[0, 1, 2, 3, 4, 5, 6], on_date=None)
        when = "every day"
    else:
        h, m = (int(x) for x in i["time"].split(":"))
        day = now.date() if (h, m) > (now.hour, now.minute) else now.date() + timedelta(days=1)
        entry.update(days=[], on_date=day.isoformat())
        when = "today" if day == now.date() else "tomorrow"
    database.add_timetable(entry)
    hub.emit({"type": "reminder_added"})
    return f"Okay. I will remind you {when} at {scheduler.clock12(i['time'])}: {entry['title']}.", True


def _tt_today(_i):
    items = scheduler.todays_entries()
    if not items:
        return "Your timetable is empty today.", True
    spoken = "; ".join(f"{scheduler.clock12(e['time'])} {e['title']}" for e in items[:6])
    return f"Today you have {len(items)} things: {spoken}.", True


def _tt_next(_i):
    e = scheduler.next_entry()
    if not e:
        return "Nothing more on your timetable today.", True
    return f"Next at {scheduler.clock12(e['time'])}: {e['title']}.", True


def _answer_language(question: str):
    key, cleaned = languages.detect(question)
    if key is None:
        setting = database.get_setting("answer_language")
        key = None if setting == "auto" else setting
    return key, cleaned


def _teach(i):
    lang, question = _answer_language(i["q"])
    ok, msg = study_teacher.start(question, lang)
    if ok:
        hub.emit({"type": "goto", "tab": "study"})
    return msg, ok


def _teach_again(i):
    ok, msg = study_teacher.again(i["step"], i["from_here"])
    if ok:
        hub.emit({"type": "goto", "tab": "study"})
        return (f"Okay, I will explain {'from ' if i['from_here'] else ''}step {i['step']} again, more simply.", True)
    return msg, ok


def _teach_replay(_i):
    ok, msg = study_teacher.replay()
    if ok:
        hub.emit({"type": "goto", "tab": "study"})
    return msg, ok


def _stop_teaching(_i):
    study_teacher.stop()
    study_assignment.stop()
    return "Okay, I stopped.", True


def _assignment_cmd(i):
    rest = i.get("rest") or ""
    live = bool(re.search(r"in front of me|\blive\b|watch|type it", rest, re.I)) or bool(database.get_setting("live_typing"))
    ok, msg = study_assignment.start(
        list(study_assignment.ATTACHMENTS), "", rest, {"live": live, "student": state.user_name})
    if ok:
        hub.emit({"type": "goto", "tab": "study"})
    return msg, ok


def _click_field(i):
    _ensure_target()
    return _swap(fields.click_field(i["kind"]))


def _search_in_bar(i):
    _ensure_target()
    ok, msg = fields.click_field("search")
    if not ok:
        return msg, False
    time.sleep(0.4)
    keyboard.type_text(i["text"])
    time.sleep(0.2)
    keyboard.press("enter")
    return f"Searching for {i['text']}.", True


def _kb_index(_i):
    return _swap(knowledge.index())


def _kb_ask(i):
    return _swap(knowledge.ask(i["q"]))


def _click_icon(i):
    _ensure_target()
    return _swap(icons.click_icon(i["name"], i.get("button", "left"), i.get("double", False)))


def _learn_icon(i):
    return _swap(icons.learn(i["name"]))


def _list_icons(_i):
    names = sorted(icons.saved_icons())
    return ("I know these icons: " + ", ".join(names) + ".") if names else "You haven't taught me any icons yet.", True


def _show_marks(_i):
    _ensure_target()
    return _swap(marks.show())


def _hide_marks(_i):
    marks.hide()
    return "Numbers hidden.", True


def _click_mark(i):
    return _swap(marks.click(i["n"], i.get("button", "left"), i.get("double", False)))


def _window_mode(i):
    hub.emit({"type": "window", "action": i["mode"]})
    return ("Switching to the small bar." if i["mode"] == "mini" else "Opening the full window."), True


def _screen_read(_i):
    return _swap(screen.read_screen(limit=350))


def _click_text(i):
    _ensure_target()
    txt = i["text"].strip().lower()
    if txt in ("center", "centre", "align center", "align centre", "center align"):
        keyboard.press("ctrl", "e")
        return "Aligned center.", True
    if txt in ("left", "align left", "left align"):
        keyboard.press("ctrl", "l")
        return "Aligned left.", True
    if txt in ("right", "align right", "right align"):
        keyboard.press("ctrl", "r")
        return "Aligned right.", True
    ok, msg = screen.click_text(i["text"], i.get("button", "left"), i.get("double", False), icon_fallback=False)
    if ok:
        return msg, True
    ok_i, msg_i = icons.click_icon(i["text"], i.get("button", "left"), i.get("double", False))
    return msg_i, ok_i


def _select_text(i):
    _ensure_target()
    target = i["text"].strip()
    if not target:
        return "What text should I select?", False
    try:
        data = screen.scan()
        tokens = [re.sub(r"[^\w]", "", t.lower(), flags=re.UNICODE) for t in target.split() if re.sub(r"[^\w]", "", t.lower(), flags=re.UNICODE)]
        words = data.get("words") or []
        n = len(tokens)
        if n:
            for idx in range(len(words) - n + 1):
                chunk = words[idx:idx + n]
                if all(re.sub(r"[^\w]", "", w["t"].lower(), flags=re.UNICODE) == tok for w, tok in zip(chunk, tokens)):
                    x1 = data["left"] + min(w["x"] for w in chunk)
                    y = data["top"] + (min(w["y"] for w in chunk) + max(w["y"] + w["h"] for w in chunk)) // 2
                    x2 = data["left"] + max(w["x"] + w["w"] for w in chunk)
                    if n == 1:
                        keyboard.click_at((x1 + x2) // 2, y, "left", double=True)
                    else:
                        keyboard.move_to(x1, y)
                        time.sleep(0.05)
                        keyboard.press("shift")
                        keyboard.move_to(x2, y)
                        keyboard.click_at(x2, y, "left", double=False)
                    return f"Selected \"{target}\".", True
    except Exception:
        pass
    keyboard.press("ctrl", "f")
    time.sleep(0.25)
    keyboard.type_text(target)
    time.sleep(0.2)
    keyboard.press("enter")
    time.sleep(0.2)
    keyboard.press("escape")
    return f"Searched and highlighted \"{target}\".", True


def _mouse_text(i):
    return _swap(screen.move_to_text(i["text"]))


def _mouse_by(i):
    keyboard.move_by(i["dx"], i["dy"])
    return "Moved the mouse.", True


def _mouse_pos(i):
    w, h = keyboard.screen_size()
    xs = {"left": w * 0.1, "center": w * 0.5, "middle": w * 0.5, "right": w * 0.9}
    ys = {"top": h * 0.1, "center": h * 0.5, "middle": h * 0.5, "bottom": h * 0.9}
    pos = i["pos"]
    x, y = w * 0.5, h * 0.5
    for word in pos.split():
        x = xs.get(word, x) if word in ("left", "right") else x
        y = ys.get(word, y) if word in ("top", "bottom") else y
    keyboard.move_to(int(x), int(y))
    return f"Mouse moved to the {pos}.", True


def _settings_page(i):
    return _swap(system_settings.open_page(i["page"]))


def _dark_mode(i):
    return _swap(system_settings.set_dark_mode(i["on"]))


def _wifi(i):
    return _swap(system_settings.set_wifi(i["on"]))


def _typing_start(_i):
    state.typing = True
    emit_state()
    return (
        "Typing mode on. Click inside your document, then just speak and I will type. "
        "Say new line, next cell, bold, or stop typing."
    ), True


def _typing_stop(_i):
    state.typing = False
    emit_state()
    return "Typing mode off.", True


def _doc_create(i):
    state.dictation = document.DictationSession(i.get("name"))
    emit_state()
    return (
        "Dictation started. Speak your text. Say 'new paragraph', 'heading ...' or 'bullet ...'. "
        "Say 'save document' when you are done or 'cancel document' to discard it."
    ), True


def _keys(i):
    _ensure_target()
    keyboard.press(*i["keys"])
    return "Done.", True


def _scroll(i):
    _ensure_target()
    amount = i.get("amount", -5)
    direction = "up" if amount > 0 else "down"
    steps = abs(int(amount))
    if whatsapp.is_front():
        return _swap(whatsapp.scroll_whatsapp(direction, amount=steps))
    keyboard.scroll(amount if direction == "up" else -steps)
    return f"Scrolled {direction}.", True


def _click(i):
    _ensure_target()
    keyboard.click(i["button"], i["double"])
    return "Clicked.", True


def _type(i):
    _ensure_target()
    if whatsapp.is_front():
        state.set_context("whatsapp")
        return whatsapp.type_in_chat(i["text"]), True
    keyboard.type_text(i["text"])
    return f"Typed: {i['text']}", True


def _send_key(_i):
    _ensure_target()
    if whatsapp.is_front():
        return _swap(whatsapp.press_send())
    keyboard.press("enter")
    return "Sent.", True


def _wa_nav(i):
    state.set_context("whatsapp")
    return _swap(whatsapp.nav(i["target"]))


def _wa_status_add(_i):
    state.set_context("whatsapp")
    return _swap(whatsapp.status_add())


def _wa_status_open(i):
    state.set_context("whatsapp")
    return _swap(whatsapp.status_open(i["who"]))


def _wa_channel(i):
    state.set_context("whatsapp")
    return _swap(whatsapp.channel_open(i["who"]))


def _wa_calibrate(i):
    state.set_context("whatsapp")
    return _swap(whatsapp.calibrate(i["kind"]))


def _wa_debug(_i):
    state.set_context("whatsapp")
    return _swap(whatsapp.debug_where())


def _file_menu(_i):
    _ensure_target()
    ok, _msg = screen.click_text("File")
    if not ok:
        keyboard.press("alt", "f")
    return "Opened the File menu.", True


def _save_as(i):
    _ensure_target()
    if "save as" not in keyboard.foreground_title().lower():
        keyboard.press("ctrl", "shift", "s")
        time.sleep(1.4)
    name = i.get("name")
    if not name:
        state.pending = {"type": "await_filename"}
        return "The Save As window is open. What name should I use?", True
    keyboard.type_text(name)
    time.sleep(0.3)
    keyboard.press("enter")
    time.sleep(0.8)
    return f"Saved as {name}.", True


def _select_what(what: str):
    if what == "word":
        keyboard.press("ctrl", "left")
        keyboard.press("ctrl", "shift", "right")
    elif what in ("line", "sentence"):
        keyboard.press("home")
        keyboard.press("shift", "end")
    elif what == "paragraph":
        keyboard.press("ctrl", "up")
        keyboard.press("ctrl", "shift", "down")
    elif what == "last word":
        keyboard.press("ctrl", "shift", "left")
    elif what in ("last line", "last sentence"):
        keyboard.press("shift", "home")
    elif what == "last paragraph":
        keyboard.press("ctrl", "shift", "up")


def _select(i):
    _ensure_target()
    _select_what(i["what"])
    return f"Selected the {i['what']}.", True


_HOTKEYS = {"bold": ("ctrl", "b"), "italic": ("ctrl", "i"), "underline": ("ctrl", "u")}


def _format(i):
    _ensure_target()
    _select_what(i.get("what") or "")
    style = i["style"]
    if style in _HOTKEYS:
        keyboard.press(*_HOTKEYS[style])
        return f"Made it {style}.", True
    for label in ("Strikethrough", "Strike through", "Strikethrough (Ctrl+Shift+X)"):
        if uia.click_named(label):
            return "Made it strikethrough.", True
    return ("I couldn't find the strikethrough button. Say 'click on strikethrough', or press it once yourself.", False)


def _greet(_i):
    return "Hello! How can I help you?", True


def _howareyou(_i):
    return "I'm doing great, thank you. What can I do for you?", True


def _thanks(_i):
    return "You're welcome!", True


def _intro(_i):
    return "I'm AIRA, your offline voice assistant. I run on this laptop and don't use any online API.", True


def _help(_i):
    return HELP, True


_HANDLERS = {
    "volume": _volume, "brightness": _brightness, "battery": _battery, "system": _system,
    "time": _time, "date": _date, "screenshot": _screenshot, "lock": _lock_pc,
    "shutdown": _shutdown, "restart": _restart, "cancel_shutdown": _cancel_shutdown,
    "media": _media, "stop_listening": _stop_listening, "open_app": _open_app, "close_app": _close_app,
    "open_edge": _open_edge, "open_youtube": _open_youtube,
    "youtube_search_enter": _youtube_search_enter, "youtube_first_video": _youtube_first_video,
    "browser_search": _browser_search, "browser_first_link": _browser_first_link, "browser_nav": _browser_nav,
    "whatsapp_first_chat": _wa_first_chat,
    "youtube_play": _youtube_play, "youtube_search": _youtube_search, "google": _google,
    "whatsapp_message": _wa_message, "whatsapp_compose": _wa_compose, "whatsapp_call": _wa_call,
    "whatsapp_open": _wa_open, "send_key": _send_key, "whatsapp_nav": _wa_nav,
    "whatsapp_status_add": _wa_status_add, "whatsapp_status_open": _wa_status_open,
    "whatsapp_channel": _wa_channel, "whatsapp_calibrate": _wa_calibrate, "whatsapp_debug": _wa_debug,
    "timetable_add": _tt_add, "timetable_today": _tt_today, "timetable_next": _tt_next,
    "teach": _teach, "teach_again": _teach_again, "teach_replay": _teach_replay, "stop_teaching": _stop_teaching, "assignment": _assignment_cmd,
    "click_field": _click_field, "search_in_bar": _search_in_bar, "kb_index": _kb_index, "kb_ask": _kb_ask,
    "click_icon": _click_icon, "learn_icon": _learn_icon, "list_icons": _list_icons, "show_marks": _show_marks,
    "hide_marks": _hide_marks, "click_mark": _click_mark, "window_mode": _window_mode,
    "screen_read": _screen_read, "click_text": _click_text, "select_text": _select_text,
    "mouse_text": _mouse_text, "mouse_by": _mouse_by, "mouse_pos": _mouse_pos,
    "settings_page": _settings_page, "dark_mode": _dark_mode, "wifi": _wifi, "office_new": _office_new,
    "spotify_play": _spotify_play, "typing_start": _typing_start, "typing_stop": _typing_stop,
    "file_menu": _file_menu, "save_as": _save_as, "format": _format, "select": _select,
    "doc_create": _doc_create, "keys": _keys, "scroll": _scroll, "click": _click, "type": _type,
    "greet": _greet, "howareyou": _howareyou, "thanks": _thanks, "intro": _intro, "help": _help,
}