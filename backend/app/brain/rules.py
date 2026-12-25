import re

NUM = (
    r"(?P<n>\d{1,3}|(?:twenty|thirty|forty|fifty|sixty|seventy|eighty|ninety)(?:[ -](?:one|two|three|four|five|six|seven|eight|nine))?"
    r"|zero|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|fifteen|hundred)"
)
_WORDS = {
    "zero": 0, "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8,
    "nine": 9, "ten": 10, "eleven": 11, "twelve": 12, "fifteen": 15, "twenty": 20, "thirty": 30,
    "forty": 40, "fifty": 50, "sixty": 60, "seventy": 70, "eighty": 80, "ninety": 90, "hundred": 100,
}

WAKE_RE = re.compile(
    r"^\W*(?:(?:hey|hi|hello|ok|okay)\W+)?(?:aira|ayra|aera|eira|aaira|ira|ayla)\b[\s,.:!?-]*", re.I
)
FILLER_RE = re.compile(
    r"^(?:please|kindly|can you|could you|would you|will you|i want you to|i want to|i would like to|i'd like to|go ahead and)\s+",
    re.I,
)


def to_number(s: str) -> int | None:
    s = s.strip().lower().replace("-", " ")
    if s.isdigit():
        return int(s)
    total, found = 0, False
    for part in s.split():
        if part in _WORDS:
            total += _WORDS[part]
            found = True
        else:
            return None
    return total if found else None


SOUND_ALIKES = [
    (r"\bwhats ?app\b|\bwatsapp\b|\bwhat sap\b|\bwhatsup\b|\bwhat'?s up(?= (?:and|then|to|on)\b)|(?<=open )what'?s up\b", "whatsapp"),
    (r"\byou ?tube\b", "youtube"), (r"\bnote ?pad\b", "notepad"), (r"\bface ?book\b", "facebook"),
    (r"\binsta ?gram\b", "instagram"), (r"\bg ?mail\b", "gmail"), (r"\bcrome\b|\bchrom\b", "chrome"),
    (r"\bmicro ?soft edge\b", "edge"), (r"\bcalculater\b", "calculator"),
]


def normalize(text: str) -> str:
    t = (text or "").replace("\u2019", "'").strip()
    for pattern, word in SOUND_ALIKES:
        t = re.sub(pattern, word, t, flags=re.I)
    t = WAKE_RE.sub("", t, count=1).strip()
    t = t.strip(" \t\r\n.,!?;:\"“”")
    t = re.sub(r"\s+", " ", t)
    for _ in range(2):
        t = FILLER_RE.sub("", t)
    return t.strip()


KEY_PHRASES = {
    "enter": ("enter",), "press enter": ("enter",), "hit enter": ("enter",),
    "escape": ("escape",), "press escape": ("escape",), "tab": ("tab",), "press tab": ("tab",),
    "backspace": ("backspace",), "press backspace": ("backspace",), "delete": ("delete",),
    "press delete": ("delete",), "space": ("space",), "press space": ("space",),
    "arrow up": ("up",), "arrow down": ("down",), "arrow left": ("left",), "arrow right": ("right",),
    "press up": ("up",), "press down": ("down",), "press left": ("left",), "press right": ("right",),
    "page up": ("pageup",), "page down": ("pagedown",), "go to top": ("ctrl", "home"), "go to bottom": ("ctrl", "end"),
    "select all": ("ctrl", "a"), "copy": ("ctrl", "c"), "copy that": ("ctrl", "c"), "copy it": ("ctrl", "c"),
    "paste": ("ctrl", "v"), "paste it": ("ctrl", "v"), "paste that": ("ctrl", "v"),
    "cut": ("ctrl", "x"), "cut that": ("ctrl", "x"), "undo": ("ctrl", "z"), "undo that": ("ctrl", "z"),
    "redo": ("ctrl", "y"), "save": ("ctrl", "s"), "save file": ("ctrl", "s"), "save this": ("ctrl", "s"),
    "new tab": ("ctrl", "t"), "close tab": ("ctrl", "w"), "next tab": ("ctrl", "tab"),
    "refresh": ("f5",), "refresh page": ("f5",), "reload": ("f5",), "reload page": ("f5",),
    "go back": ("alt", "left"), "go forward": ("alt", "right"), "full screen": ("f11",), "fullscreen": ("f11",),
    "switch window": ("alt", "tab"), "switch app": ("alt", "tab"), "next window": ("alt", "tab"),
    "close window": ("alt", "f4"), "close this window": ("alt", "f4"), "close this": ("alt", "f4"),
    "minimize window": ("win", "down"), "minimise window": ("win", "down"),
    "maximize window": ("win", "up"), "maximise window": ("win", "up"),
    "show desktop": ("win", "d"), "minimize all": ("win", "d"), "minimise all": ("win", "d"),
    "task view": ("win", "tab"),
    "bold": ("ctrl", "b"), "italic": ("ctrl", "i"), "underline": ("ctrl", "u"),
    "new slide": ("ctrl", "m"), "start slideshow": ("f5",), "present": ("f5",),
    "next slide": ("pagedown",), "previous slide": ("pageup",),
    "save as": ("f12",), "print": ("ctrl", "p"), "find": ("ctrl", "f"), "new document": ("ctrl", "n"),
    "next cell": ("tab",), "next row": ("enter",), "previous cell": ("shift", "tab"),
}
KEY_PHRASES.update({
    "center": ("ctrl", "e"), "centre": ("ctrl", "e"), "align center": ("ctrl", "e"), "align centre": ("ctrl", "e"),
    "center align": ("ctrl", "e"), "align left": ("ctrl", "l"), "left align": ("ctrl", "l"),
    "align right": ("ctrl", "r"), "right align": ("ctrl", "r"), "justify": ("ctrl", "j"), "align justify": ("ctrl", "j"),
    "bullets": ("ctrl", "shift", "l"), "make bullets": ("ctrl", "shift", "l"), "bullet list": ("ctrl", "shift", "l"),
    "bigger font": ("ctrl", "shift", "period"), "increase font size": ("ctrl", "shift", "period"),
    "make it bigger": ("ctrl", "shift", "period"), "smaller font": ("ctrl", "shift", "comma"),
    "decrease font size": ("ctrl", "shift", "comma"), "make it smaller": ("ctrl", "shift", "comma"),
    "superscript": ("ctrl", "shift", "equals"), "subscript": ("ctrl", "equals"),
    "new page": ("ctrl", "enter"), "page break": ("ctrl", "enter"),
    "heading one": ("ctrl", "alt", "1"), "heading 1": ("ctrl", "alt", "1"), "heading two": ("ctrl", "alt", "2"),
    "heading 2": ("ctrl", "alt", "2"), "normal text": ("ctrl", "shift", "n"), "clear formatting": ("ctrl", "space"),
    "find": ("ctrl", "f"), "replace": ("ctrl", "h"), "print": ("ctrl", "p"),
})
_KEY_WORDS = {
    "control": "ctrl", "ctrl": "ctrl", "shift": "shift", "alt": "alt", "windows": "win", "win": "win", "window": "win",
    "enter": "enter", "return": "enter", "escape": "escape", "esc": "escape", "tab": "tab", "space": "space",
    "spacebar": "space", "backspace": "backspace", "delete": "delete", "home": "home", "end": "end", "insert": "insert",
    "capslock": "capslock", "numlock": "numlock", "pageup": "pageup", "pagedown": "pagedown", "printscreen": "printscreen",
    "up": "up", "down": "down", "left": "left", "right": "right", "menu": "apps", "period": "period", "dot": "period",
    "comma": "comma", "equals": "equals", "minus": "minus", "slash": "slash",
}


def parse_combo(text: str) -> list[str] | None:
    t = text.lower().strip()
    for a, b in (("page up", "pageup"), ("page down", "pagedown"), ("caps lock", "capslock"), ("num lock", "numlock"),
                 ("print screen", "printscreen"), ("up arrow", "up"), ("down arrow", "down"), ("left arrow", "left"),
                 ("right arrow", "right"), ("arrow up", "up"), ("arrow down", "down"), ("arrow left", "left"),
                 ("arrow right", "right"), (" plus ", " ")):
        t = t.replace(a, b)
    keys = []
    for tok in t.split():
        if tok in _KEY_WORDS:
            keys.append(_KEY_WORDS[tok])
        elif re.fullmatch(r"f(?:[1-9]|1[0-2])", tok):
            keys.append(tok)
        elif re.fullmatch(r"[a-z0-9]", tok):
            keys.append(tok)
        else:
            return None
    return keys or None


def parse_clock(text: str) -> str | None:
    t = text.lower().strip().replace(".", "")
    if t == "noon":
        return "12:00"
    if t == "midnight":
        return "00:00"
    m = re.fullmatch(r"(\d{1,2})(?::(\d{2}))?\s*(am|pm|a m|p m)?", t)
    if not m:
        return None
    hour, minute, mer = int(m.group(1)), int(m.group(2) or 0), (m.group(3) or "").replace(" ", "")
    if minute > 59 or hour > 23:
        return None
    if mer:
        if hour > 12 or hour == 0:
            return None
        hour = (hour % 12) + (12 if mer == "pm" else 0)
    elif hour <= 12 and not m.group(2):
        return None
    return f"{hour:02d}:{minute:02d}"


_TRAIL_STRIP = re.compile(r"\s+(?:this|that|the|it)?\s*(?:line|paragraph|text|selection|selected text|word|document)?$")
ANY = r"[\w\u0600-\u06ff' .-]"

MSG_PATTERNS = [
    rf"^(?:send|write|drop)\s+(?:a\s+|an\s+)?(?:whatsapp\s+)?(?:message|msg|text)\s+to\s+(?P<who>{ANY}+?)\s+(?:on whatsapp\s+)?(?:saying|say|that says|which says|that|with|:)\s*(?P<msg>.+)$",
    rf"^(?:message|msg|text|whatsapp)\s+(?P<who>[\w\u0600-\u06ff']+(?: [\w\u0600-\u06ff']+)?)\s+(?:saying|say|that says|that|:)\s*(?P<msg>.+)$",
    rf"^send\s+(?P<who>[\w\u0600-\u06ff']+)\s+(?:a\s+)?(?:whatsapp\s+)?(?:message|msg|text)\s*(?:saying|say|that|:)?\s*(?P<msg>.+)$",
    rf"^tell\s+(?P<who>[\w\u0600-\u06ff']+)\s+(?:on whatsapp\s+)?(?:that\s+)?(?P<msg>.+)$",
]
COMPOSE_PATTERNS = [
    rf"^(?:send|write|drop)\s+(?:a\s+|an\s+)?(?:whatsapp\s+)?(?:message|msg|text)\s+to\s+(?P<who>{ANY}+?)(?:\s+on whatsapp)?$",
    r"^(?:message|msg|text|whatsapp)\s+(?P<who>[\w\u0600-\u06ff']+(?: [\w\u0600-\u06ff']+)?)$",
]
CALL_RE = re.compile(
    r"^(?:whatsapp\s+)?(?:(?:make|start|give|place)\s+a\s+)?(?:(?P<k1>video|voice|audio)\s+)?(?:call|ring|dial|phone)\s+(?:to\s+)?"
    rf"(?P<who>{ANY}+?)(?:\s+(?:on|via|through|using)\s+whatsapp)?(?:\s+(?P<k2>video|voice|audio)(?:\s+call)?)?$",
    re.I,
)
DOC_RE = re.compile(
    r"^(?:create|make|start|begin|write|new|open a new|open new)\s+(?:a\s+|an\s+|the\s+)?(?:new\s+)?(?:word\s+)?"
    r"(?:document|doc|note|notes|letter|file|report|essay)(?:\s+(?:called|named|titled|about|on|for))?\s*(?P<name>.*)$",
    re.I,
)
YT_PLAY_RE = re.compile(
    r"^(?:open youtube(?: and)?\s+|on youtube\s+)?(?:play|put on|listen to|watch|stream)\s+(?P<q>.+?)(?:\s+(?:on|in|from|at)\s+youtube)?$",
    re.I,
)
YT_SEARCH_RE = re.compile(r"^(?:search|find|look up)\s+(?:for\s+)?(?P<q>.+?)\s+(?:on|in)\s+youtube$", re.I)
GOOGLE_RE = re.compile(
    r"^(?:search|google|look up|find|search for|search the web for)\s+(?:for\s+)?(?P<q>.+?)(?:\s+(?:on|in)\s+(?:google|the web|the internet|chrome))?$",
    re.I,
)
OPEN_RE = re.compile(
    r"^(?:open|launch|start|run|go to|bring up|show me)\s+(?:the\s+|my\s+)?(?P<app>.+?)(?:\s+(?:app|application|program|please))?$", re.I
)
CLOSE_RE = re.compile(
    r"^(?:close|quit|exit|kill|terminate|shut)\s+(?:down\s+)?(?:the\s+|my\s+)?(?P<app>.+?)(?:\s+(?:app|application|window|program))?$", re.I
)
BROWSER_RE = re.compile(
    r"\s+(?:in|on|using|with|via|through)\s+(?:the\s+)?(?P<b>google chrome|chrome|microsoft edge|edge|firefox|mozilla firefox)$", re.I
)
PAGES = (r"wi-?fi|bluetooth|display|sound|battery|power|apps|windows update|update|privacy|personali[sz]ation|"
         r"notifications|storage|night light|default apps|mouse|keyboard|accounts|time|language|network")
SETTINGS_RE1 = re.compile(rf"^(?:open|show|go to|launch)\s+(?:the\s+|my\s+)?(?P<p>{PAGES})\s+settings?$", re.I)
SETTINGS_RE2 = re.compile(rf"^(?:open\s+)?(?:windows\s+)?settings\s+(?:for\s+)?(?P<p>{PAGES})$", re.I)
OFFICE_RE = re.compile(
    r"^(?:create|make|open|start|new)\s+(?:a\s+|an\s+)?(?:new\s+)?(?P<k>wps(?: office)?(?: writer| document| doc)?|word(?: document| doc)?|writer|"
    r"excel(?: sheet| spreadsheet)?|spreadsheets?|wps (?:spreadsheets?|excel)|powerpoint(?: presentation)?|presentation|wps (?:presentation|ppt)|ppt)$",
    re.I,
)
CLICK_TEXT_RE = re.compile(r"^(?P<d>double\s+|right\s+)?click(?:\s+on)?\s+(?:the\s+)?(?P<txt>.+)$", re.I)
SELECT_TEXT_RE = re.compile(r"^(?:select|highlight|mark)\s+(?:the\s+)?(?:word|text)?\s*(?P<txt>.+)$", re.I)
PRESS_TEXT_RE = re.compile(r"^(?:tap|press|choose)\s+(?:on\s+)?(?:the\s+)?(?P<txt>.+?)(?:\s+button)?$", re.I)
TYPE_RE = re.compile(r"^(?:type|dictate|enter text|write)\s*:?\s+(?P<txt>.+)$", re.I)

TARGET = r"(?:document|notepad|file|page|word|excel|sheet|doc|editor|wps|slide|cell)"
TYPE_MSG_RE = re.compile(r"^(?:type|write)\s+(?:a\s+)?(?:message|msg)\s*[:,\-]?\s*(?P<txt>.+)$", re.I)
TYPE_THIS_RE = re.compile(
    rf"^(?:type|write|enter)\s+(?:this|the following|the text|these words)(?:\s+(?:message|text|sentence|line))?(?:\s+(?:in|into|on)\s+(?:the\s+)?[\w ]+?)?\s*[:,\-]\s*(?P<txt>.+)$", re.I
)
TYPE_THIS_IN_RE = re.compile(
    rf"^(?:type|write|enter)\s+(?:this|the following|the text|these words)\s+(?:in|into|on)\s+(?:the\s+)?{TARGET}\s+(?P<txt>.+)$", re.I
)
FMT_STYLE = r"(?P<style>bold|italics?|underline|strike ?through|strikethrough|strike)"
FMT_WHAT = r"(?P<what>(?:last\s+)?(?:word|line|text|selection|sentence|paragraph))"
FMT_RE1 = re.compile(rf"^(?:make|set|turn|apply)\s+(?:this|the|that|selected|it)?\s*{FMT_WHAT}?\s*(?:to\s+be\s+|into\s+|in\s+)?{FMT_STYLE}$", re.I)
FMT_RE2 = re.compile(rf"^{FMT_STYLE}(?:\s+(?:(?:this|the|that)\s+)?{FMT_WHAT})?$", re.I)
SAVE_AS_RE = re.compile(
    r"^(?:save|store)(?:\s+(?:this|it|the file|the document|file|document|this file|this document))?\s*"
    r"(?:with(?:\s+the)?\s+name|in(?:\s+the)?\s+name|as|named|called|by the name|under the name)\s+(?P<name>.+)$", re.I
)
ORDINALS = {"first": 1, "1st": 1, "one": 1, "second": 2, "2nd": 2, "two": 2, "third": 3, "3rd": 3, "three": 3,
            "fourth": 4, "4th": 4, "fifth": 5, "5th": 5}
ORD = r"(?P<n>first|second|third|fourth|fifth|1st|2nd|3rd|4th|5th|one|two|three|\d)"


def _ordinal(word: str | None) -> int:
    if not word:
        return 1
    w = word.lower()
    return ORDINALS.get(w) or (int(w) if w.isdigit() else 1)


def _style(word: str) -> str:
    w = word.lower().replace(" ", "")
    if w.startswith("strike"):
        return "strikethrough"
    return "italic" if w.startswith("ital") else w


def _split_browser(t: str):
    m = BROWSER_RE.search(t)
    if not m:
        return t, None
    b = m.group("b").lower()
    name = "chrome" if "chrome" in b else ("edge" if "edge" in b else "firefox")
    return t[: m.start()].strip(), name


def _clean_who(who: str) -> str:
    who = re.sub(r"^(?:my|to|the)\s+", "", who.strip(), flags=re.I)
    return who.strip(" .,")


def parse(raw: str) -> dict | None:
    t = normalize(raw)
    if not t:
        return None
    tl = t.lower()
    t2, browser = _split_browser(t)

    if re.fullmatch(r"(?:stop|pause|quit) (?:the )?(?:listening|microphone|mic)|go to sleep|sleep mode|goodbye|good bye|bye|that'?s all|that is all", tl):
        return {"action": "stop_listening"}
    if re.fullmatch(r"(?:what can you do|what can i say|help|help me|show commands|commands|what are your commands)", tl):
        return {"action": "help"}
    if re.fullmatch(r"(?:who are you|what is your name|what's your name|tell me about yourself)", tl):
        return {"action": "intro"}
    if re.fullmatch(r"(?:thank you|thanks|thank you so much|thanks a lot|shukriya)(?: aira)?", tl):
        return {"action": "thanks"}
    if re.match(r"^(?:hello|hi|hey|salam|salaam|assalam o alaikum|assalamualaikum|as-salamu alaykum|good morning|good evening|good afternoon)\b", tl) and len(tl.split()) <= 4:
        return {"action": "greet"}
    if re.fullmatch(r"how are you(?: doing)?(?: today)?", tl):
        return {"action": "howareyou"}

    if re.fullmatch(r"(?:start|begin|enable)\s+typing(?:\s+mode)?|typing mode(?:\s+on)?|dictation mode|type (?:for me|what i say)|start dictation", tl):
        return {"action": "typing_start"}
    if re.fullmatch(r"(?:stop|end|exit|disable)\s+typing(?:\s+mode)?|stop dictation|typing mode off", tl):
        return {"action": "typing_stop"}

    if re.search(r"\b(?:volume|sound|audio|speakers?|louder|quieter)\b|\bmute\b|\bunmute\b", tl):
        if re.search(r"\b(?:unmute|mute)\b", tl) and not re.search(r"\b(?:microphone|mic)\b", tl):
            return {"action": "volume", "mode": "mute"}
        up = re.search(r"\b(?:up|louder|higher|increase|raise|more|boost)\b", tl)
        down = re.search(r"\b(?:down|lower|quieter|decrease|reduce|less|softer)\b", tl)
        amount = None
        m_by = re.search(NUM + r"\s*(?:%|percent)", tl)
        if m_by:
            amount = to_number(m_by.group("n"))
        if up or down:
            return {"action": "volume", "mode": "up" if up and not down else "down", "amount": amount or 10}
        m = re.search(r"(?:to|at)\s+" + NUM, tl) or re.search(r"\b(?:volume|sound)\s+" + NUM, tl)
        if m and to_number(m.group("n")) is not None:
            return {"action": "volume", "mode": "set", "amount": to_number(m.group("n"))}

    if re.search(r"\b(?:brightness|brighter|dimmer|dim the screen)\b", tl):
        up = re.search(r"\b(?:up|brighter|higher|increase|raise|more)\b", tl)
        down = re.search(r"\b(?:down|dimmer|dim|lower|decrease|reduce|less)\b", tl)
        m_by = re.search(NUM + r"\s*(?:%|percent)", tl)
        amount = to_number(m_by.group("n")) if m_by else None
        if up or down:
            return {"action": "brightness", "mode": "up" if up and not down else "down", "amount": amount or 20}
        m = re.search(r"(?:to|at)\s+" + NUM, tl) or re.search(r"\bbrightness\s+" + NUM, tl)
        if m and to_number(m.group("n")) is not None:
            return {"action": "brightness", "mode": "set", "amount": to_number(m.group("n"))}

    if re.search(r"\bbattery\b|\bcharging\b|how much charge|charge (?:level|left|status|percentage)", tl):
        return {"action": "battery"}
    if re.search(r"\b(?:cpu|ram|memory usage|system status|system info|system information|computer status|pc status)\b|how is my (?:pc|computer|laptop)", tl):
        return {"action": "system"}
    if re.search(r"\bwhat(?:'s| is) the time\b|\bwhat time\b|\bcurrent time\b|\btime now\b|\btell me the time\b", tl):
        return {"action": "time"}
    if re.search(r"\bwhat(?:'s| is)? (?:the )?(?:date|day)\b|\btoday'?s date\b|\bwhat day is it\b|\bdate today\b", tl):
        return {"action": "date"}

    if re.search(r"\b(?:take|capture)\b.*\bscreen ?shot\b|^screen ?shot$|\bcapture (?:the )?screen\b", tl):
        return {"action": "screenshot"}
    if re.search(r"\block (?:the |my )?(?:computer|pc|laptop|screen|system)\b|^lock$", tl):
        return {"action": "lock"}
    if re.search(r"\bcancel (?:the )?(?:shutdown|restart)\b|\babort (?:the )?shutdown\b", tl):
        return {"action": "cancel_shutdown"}
    if re.search(r"\bshut ?down (?:the |my )?(?:computer|pc|laptop|system)\b|\bturn off (?:the |my )?(?:computer|pc|laptop)\b|^shut ?down$", tl):
        return {"action": "shutdown"}
    if re.search(r"\b(?:restart|reboot)\b(?: (?:the |my )?(?:computer|pc|laptop|system))?$", tl):
        return {"action": "restart"}

    if re.fullmatch(r"(?:pause|stop|resume|continue|play|unpause)(?: (?:the )?(?:music|song|video|track|playback|youtube))?", tl):
        return {"action": "media", "key": "play_pause"}
    if re.fullmatch(r"(?:next|skip)(?: (?:the )?(?:song|track|video|one))?", tl):
        return {"action": "media", "key": "next_track"}
    if re.fullmatch(r"(?:previous|last|go to the previous)(?: (?:the )?(?:song|track|video))?", tl):
        return {"action": "media", "key": "prev_track"}

    if re.fullmatch(r"(?:open|launch|start)\s+(?:microsoft\s+)?edge", tl):
        return {"action": "open_edge"}
    if re.fullmatch(r"(?:open|launch|start)\s+youtube", tl):
        return {"action": "open_youtube", "browser": browser or "edge"}
    m = re.match(r"^search\s+(?P<q>.+?)\s+and\s+press\s+enter$", t2, re.I)
    if m:
        q = m.group("q").strip()
        if "youtube" in q.lower():
            q = re.sub(r"\b(?:on|in)\s+youtube\b", "", q, flags=re.I).strip()
            return {"action": "youtube_search_enter", "q": q, "browser": browser or "edge"}
        return {"action": "browser_search", "q": q, "browser": browser or "edge"}
    if re.fullmatch(r"(?:click|open|play)\s+(?:the\s+)?first\s+video", tl):
        return {"action": "youtube_first_video"}
    if re.fullmatch(r"(?:click|open)\s+(?:the\s+)?first\s+link", tl):
        return {"action": "browser_first_link"}
    if re.fullmatch(r"(?:click|open)\s+(?:the\s+)?first\s+(?:name|chat|contact)", tl):
        return {"action": "whatsapp_first_chat"}
    if re.fullmatch(r"(?:go|navigate)\s+(?:back|forward)|(?:open\s+)?new\s+tab|close\s+(?:current\s+)?tab", tl):
        mode = "back" if "back" in tl else ("forward" if "forward" in tl else ("new_tab" if "new" in tl else "close_tab"))
        return {"action": "browser_nav", "mode": mode}

    if re.fullmatch(r"(?:send|send it|send this|send the message|send message|press send|click send|hit send)", tl):
        return {"action": "send_key"}
    m = re.fullmatch(r"(?:calibrate|set up|learn|teach you)\s+(?:the\s+)?(?:whatsapp\s+)?(voice|video)\s+call(?:\s+button)?", tl)
    if m:
        return {"action": "whatsapp_calibrate", "kind": m.group(1)}
    if re.fullmatch(r"(?:debug|test|check|show me)\s+whatsapp(?:\s+(?:buttons|clicks|positions))?|show where you click", tl):
        return {"action": "whatsapp_debug"}
    m = re.fullmatch(r"(?:click|tap|open|go to|show|switch to|select)(?:\s+on)?\s+(?:the\s+)?(status|channels?|calls?|communities|community|chats?)(?:\s+(?:tab|section|page|icon|button))?", tl)
    if m:
        word = m.group(1)
        target = ("status" if word == "status" else "channels" if word.startswith("channel") else "calls" if word.startswith("call")
                  else "communities" if word.startswith("communit") else "chats")
        return {"action": "whatsapp_nav", "target": target}
    if re.fullmatch(r"(?:(?:click|tap|open)\s+)?(?:on\s+)?add (?:a )?(?:new )?status|(?:post|upload|create) (?:a )?(?:new )?status|new status", tl):
        return {"action": "whatsapp_status_add"}
    m = (re.match(r"^(?:click|open|tap|show|view|see|play)(?:\s+on)?\s+status\s+of\s+(?P<who>.+)$", t, re.I)
         or re.match(r"^(?:click|open|tap|show|view|see|play)(?:\s+on)?\s+(?:the\s+)?(?P<who>.+?)(?:'s)?\s+status$", t, re.I))
    if m:
        return {"action": "whatsapp_status_open", "who": _clean_who(m.group("who"))}
    m = (re.match(r"^(?:click|open|tap|show)(?:\s+on)?\s+(?:the\s+)?channel\s+(?P<who>.+)$", t, re.I)
         or re.match(r"^(?:click|open|tap|show)(?:\s+on)?\s+(?:the\s+)?(?P<who>.+?)\s+channel$", t, re.I))
    if m:
        return {"action": "whatsapp_channel", "who": _clean_who(m.group("who"))}

    if re.fullmatch(r"(?:open|launch|start) whatsapp", tl):
        return {"action": "open_app", "app": "whatsapp"}
    m = re.match(r"^(?:search|find|open|go to|look for)\s+(?:the\s+)?(?:chat\s+(?:with|of)\s+)?(?P<who>.+?)\s+(?:in|on)\s+whatsapp$", t, re.I)
    if m and _clean_who(m.group("who")):
        return {"action": "whatsapp_open", "who": _clean_who(m.group("who"))}
    m = re.match(r"^(?:open|go to)\s+(?:the\s+)?chat\s+(?:with\s+|of\s+)?(?P<who>.+)$", t, re.I)
    if m:
        return {"action": "whatsapp_open", "who": _clean_who(m.group("who"))}
    m = re.match(r"^(?:(?:start|make|give|place)\s+a\s+)?(?:whatsapp\s+)?(?P<k>video|voice|audio)\s+call(?:\s+(?:him|her|them|now|this person|this chat))?$", t, re.I)
    if m:
        return {"action": "whatsapp_call", "who": None, "video": m.group("k").lower() == "video"}
    m = CALL_RE.match(t)
    if m:
        who = _clean_who(m.group("who"))
        kind = (m.group("k1") or m.group("k2") or "").lower()
        video = kind == "video" or bool(re.search(r"\bvideo call\b", tl))
        if who.lower() in ("him", "her", "them", "now", "this person", "this chat"):
            return {"action": "whatsapp_call", "who": None, "video": video}
        if who.lower() not in ("", "me", "back"):
            return {"action": "whatsapp_call", "who": who, "video": video}
    for pat in MSG_PATTERNS:
        m = re.match(pat, t, re.I)
        if m:
            who = _clean_who(m.group("who"))
            if who.lower() in ("me", "us", "you", "i", "a", "an", ""):
                continue
            return {"action": "whatsapp_message", "who": who, "msg": m.group("msg").strip()}
    for pat in COMPOSE_PATTERNS:
        m = re.match(pat, t, re.I)
        if m:
            who = _clean_who(m.group("who"))
            if who.lower() not in ("me", "us", "you", "i", ""):
                return {"action": "whatsapp_compose", "who": who}
    m = re.match(r"^(?:send|reply)(?:\s+(?:a|with))?(?:\s+(?:whatsapp\s+)?(?:message|msg|text))?\s*(?:saying|say|that says|that|:)\s*(?P<msg>.+)$", t, re.I)
    if m:
        return {"action": "whatsapp_message", "who": None, "msg": m.group("msg").strip()}
    if re.fullmatch(r"(?:send|write)\s+(?:a\s+)?(?:whatsapp\s+)?(?:message|msg|text)", tl):
        return {"action": "whatsapp_compose", "who": None}

    m = SETTINGS_RE1.match(t) or SETTINGS_RE2.match(t)
    if m:
        return {"action": "settings_page", "page": m.group("p").lower()}
    if re.fullmatch(r"(?:turn on|turn|switch to|enable|set)\s+dark mode(?:\s+on)?|dark mode(?:\s+on)?|turn dark mode on", tl):
        return {"action": "dark_mode", "on": True}
    if re.fullmatch(r"(?:turn off|disable)\s+dark mode|(?:turn on|switch to|enable|set)\s+light mode|light mode(?:\s+on)?|turn dark mode off", tl):
        return {"action": "dark_mode", "on": False}
    m = re.fullmatch(r"(?:turn|switch)\s+(on|off)\s+(?:the\s+)?wi-?fi|(?:turn\s+)?wi-?fi\s+(on|off)|(enable|disable)\s+(?:the\s+)?wi-?fi", tl)
    if m:
        word = m.group(1) or m.group(2) or m.group(3)
        return {"action": "wifi", "on": word in ("on", "enable")}

    m = OFFICE_RE.match(t)
    if m:
        k = m.group("k").lower()
        if re.search(r"excel|spreadsheet", k):
            kind = "sheet"
        elif re.search(r"powerpoint|presentation|ppt", k):
            kind = "slides"
        else:
            kind = "writer"
        ms_first = "wps" not in k and bool(re.search(r"word|excel|powerpoint", k))
        return {"action": "office_new", "kind": kind, "ms_first": ms_first}

    if re.fullmatch(r"(?:open|show)\s+(?:my\s+|the\s+)?(?:aira\s+)?documents?(?:\s+folder)?", tl):
        return {"action": "open_app", "app": "aira documents"}
    m = DOC_RE.match(t)
    if m:
        return {"action": "doc_create", "name": m.group("name").strip()}

    m = (re.fullmatch(r"(?:type|write|enter|put)\s+(?P<txt>.+?)\s+(?:in|into|on)\s+(?:the\s+)?search\s*(?:bar|box|field)", t, re.I)
         or re.fullmatch(r"search\s+(?:for\s+)?(?P<txt>.+?)\s+(?:in|on|using)\s+(?:the\s+)?search\s*(?:bar|box|field)", t, re.I))
    if m:
        return {"action": "search_in_bar", "text": m.group("txt").strip()}

    if re.fullmatch(r"stop (?:teaching|explaining|the lesson|writing the answer)", tl):
        return {"action": "stop_teaching"}
    m = re.fullmatch(rf"(?:explain|teach|repeat|say|show)\s+(?:me\s+)?(?:the\s+)?(?:step|line)\s+{NUM}\s+again(?:\s+(?:in an easier way|more simply|simply|easily|slowly))?", tl)
    if m and to_number(m.group("n")):
        return {"action": "teach_again", "step": to_number(m.group("n")), "from_here": False}
    m = (re.fullmatch(rf"(?:explain|teach)\s+(?:me\s+)?again\s+from\s+(?:the\s+)?(?:step|line)\s+{NUM}(?:\s+.*)?", tl)
         or re.fullmatch(rf"(?:explain|teach)\s+(?:me\s+)?(?:step|line)\s+{NUM}\s+(?:onwards|onward|and the rest)(?:\s+again)?", tl)
         or re.fullmatch(rf"(?:from|starting from)\s+(?:the\s+)?(?:step|line)\s+{NUM}\s+(?:explain|teach)(?:\s+me)?\s+again", tl))
    if m and to_number(m.group("n")):
        return {"action": "teach_again", "step": to_number(m.group("n")), "from_here": True}
    if re.fullmatch(r"(?:start again|explain (?:it |everything )?again|teach (?:it )?again|explain again from the (?:start|beginning)|start the lesson again|again from (?:the )?start)", tl):
        return {"action": "teach_replay"}
    m = re.match(r"^(?:do|make|write|complete|finish|create|prepare)\s+(?:this|my|the)\s+(?:assignment|homework)(?:\s+(?P<rest>.+))?$", t, re.I)
    if m:
        return {"action": "assignment", "rest": (m.group("rest") or "").strip()}
    m = re.match(r"^(?:explain|teach me|teach|solve|dry run|trace|derive|differentiate|integrate|prove|help me (?:understand|solve|with))\s+(?P<q>.+)$", t, re.I)
    if m:
        return {"action": "teach", "q": t}

    CLOCK = r"(?P<time>\d{1,2}(?::\d{2})?\s*(?:a\.?m\.?|p\.?m\.?)?|noon|midnight)"
    m = (re.match(rf"^(?:remind me|set (?:a )?reminder|add (?:a )?reminder|add (?:to )?(?:my )?(?:timetable|schedule))\s+(?:at|for)\s+{CLOCK}\s*(?:to|for|that|:|,)?\s*(?P<what>.+)$", t, re.I)
         or re.match(rf"^remind me to\s+(?P<what>.+?)\s+at\s+{CLOCK}$", t, re.I))
    if m:
        what = m.group("what").strip()
        daily = bool(re.search(r"\b(?:every day|daily|everyday)\b", what, re.I))
        what = re.sub(r"\s*\b(?:every day|daily|everyday)\b", "", what, flags=re.I).strip(" ,.")
        return {"action": "timetable_add", "time": parse_clock(m.group("time")), "raw_time": m.group("time"),
                "what": what, "daily": daily}
    if re.fullmatch(r"(?:what(?:'s| is)|show|tell me|read)\s+(?:my\s+)?(?:schedule|timetable|plan|reminders|tasks)(?:\s+(?:for\s+)?today)?|what do i have today", tl):
        return {"action": "timetable_today"}
    if re.fullmatch(r"what(?:'s| is) next(?:\s+on\s+my\s+(?:schedule|timetable))?|(?:my\s+)?next (?:task|reminder)", tl):
        return {"action": "timetable_next"}

    if re.fullmatch(r"(?:index|scan|learn|read|update)\s+(?:my\s+)?(?:documents|notes|files|knowledge|knowledge base)", tl):
        return {"action": "kb_index"}
    m = (re.match(r"^(?:search|find|look)(?:\s+in)?\s+my\s+(?:documents|notes|files|pdfs?)(?:\s+for)?\s+(?P<q>.+)$", t, re.I)
         or re.match(r"^ask\s+my\s+(?:documents|notes|files|pdfs?)\s+(?:about\s+)?(?P<q>.+)$", t, re.I)
         or re.match(r"^what\s+do\s+my\s+(?:documents|notes|files|pdfs?)\s+say\s+about\s+(?P<q>.+)$", t, re.I))
    if m:
        return {"action": "kb_ask", "q": m.group("q").strip()}

    m = re.match(r"^(?:play|search|find|put on)\s+(?P<q>.+?)\s+(?:on|in)\s+spotify$", t, re.I)
    if m:
        return {"action": "spotify_play", "q": m.group("q").strip()}
    m = re.match(
        rf"^(?:search|find|look up)(?:\s+for)?\s+(?P<q>.+?)(?:\s+(?:songs?|videos?|music))?\s+(?:and|then)\s+play"
        rf"(?:\s+(?:the\s+)?{ORD})?(?:\s+(?:video|one|result|song|it|this))?(?:\s+on youtube)?$", t2, re.I)
    if m:
        return {"action": "youtube_play", "q": m.group("q").strip(), "browser": browser, "n": _ordinal(m.group("n"))}
    m = re.match(rf"^play\s+(?:the\s+)?{ORD}\s+(?:video|one|result|song)$", t2, re.I)
    if m:
        return {"action": "youtube_play", "q": None, "browser": browser, "n": _ordinal(m.group("n"))}
    m = YT_SEARCH_RE.match(t2)
    if m:
        return {"action": "youtube_search", "q": m.group("q").strip(), "browser": browser}
    m = YT_PLAY_RE.match(t2)
    if m:
        return {"action": "youtube_play", "q": m.group("q").strip(), "browser": browser}
    m = GOOGLE_RE.match(t2)
    if m:
        return {"action": "google", "q": m.group("q").strip(), "browser": browser}

    if re.fullmatch(r"(?:open|click|show)\s+(?:the\s+)?file\s+menu|file menu", tl):
        return {"action": "file_menu"}
    m = SAVE_AS_RE.match(t)
    if m:
        return {"action": "save_as", "name": m.group("name").strip(" .\"'")}
    if re.fullmatch(r"save as|open save as|click save as", tl):
        return {"action": "save_as", "name": None}
    m = FMT_RE1.match(t) or FMT_RE2.match(t)
    if m:
        return {"action": "format", "style": _style(m.group("style")), "what": (m.group("what") or "").lower()}
    m = re.fullmatch(r"select\s+(?:this\s+|the\s+|current\s+)?((?:last\s+)?(?:word|line|paragraph|sentence))", tl)
    if m:
        return {"action": "select", "what": m.group(1)}

    if tl in ("click center", "click centre", "click align center", "click center align", "center text", "centre text"):
        return {"action": "keys", "keys": ["ctrl", "e"], "label": "align center"}
    if tl in ("click left", "click align left", "click left align"):
        return {"action": "keys", "keys": ["ctrl", "l"], "label": "align left"}
    if tl in ("click right", "click align right", "click right align"):
        return {"action": "keys", "keys": ["ctrl", "r"], "label": "align right"}

    if tl in KEY_PHRASES:
        return {"action": "keys", "keys": list(KEY_PHRASES[tl]), "label": tl}
    stripped = _TRAIL_STRIP.sub("", tl)
    if stripped != tl and stripped in ("center", "centre", "align center", "align left", "align right", "justify",
                                       "bullets", "bigger font", "smaller font", "superscript", "subscript"):
        return {"action": "keys", "keys": list(KEY_PHRASES[stripped]), "label": stripped}
    m = re.fullmatch(r"(?:press|hit|hold|push)\s+(?P<combo>.+)", tl)
    if m:
        combo = parse_combo(m.group("combo"))
        if combo:
            return {"action": "keys", "keys": combo, "label": tl}
    m = re.fullmatch(r"scroll\s+(up|down)(?:\s+(a lot|more|a little|little|a bit|bit))?", tl)
    if m:
        amount = 10 if m.group(2) in ("a lot", "more") else (2 if m.group(2) else 5)
        return {"action": "scroll", "amount": amount if m.group(1) == "up" else -amount}
    if re.fullmatch(r"(?:left\s+)?click(?: here)?", tl):
        return {"action": "click", "button": "left", "double": False}
    if re.fullmatch(r"right click", tl):
        return {"action": "click", "button": "right", "double": False}
    if re.fullmatch(r"double click", tl):
        return {"action": "click", "button": "left", "double": True}
    m = re.fullmatch(r"(?:what(?:'s| is) on (?:my |the )?screen|read (?:my |the )?screen|what do you see|what can you see|describe (?:my |the )?screen|look at (?:my |the )?screen)", tl)
    if m:
        return {"action": "screen_read"}
    m = re.fullmatch(r"(?:move|put)\s+(?:the\s+)?(?:mouse|cursor|pointer)\s+(up|down|left|right)(?:\s+(?:by\s+)?(\d{1,4}))?", tl)
    if m:
        dist = int(m.group(2) or 150)
        dx, dy = {"up": (0, -dist), "down": (0, dist), "left": (-dist, 0), "right": (dist, 0)}[m.group(1)]
        return {"action": "mouse_by", "dx": dx, "dy": dy}
    m = re.fullmatch(r"(?:move|put)\s+(?:the\s+)?(?:mouse|cursor|pointer)\s+(?:to\s+(?:the\s+)?)?(center|middle|top left|top right|bottom left|bottom right|top|bottom|left|right)", tl)
    if m:
        return {"action": "mouse_pos", "pos": m.group(1)}
    m = re.match(r"^(?:point at|move (?:the )?(?:mouse|cursor|pointer) to)\s+(?:the\s+)?(?P<txt>.+)$", t, re.I)
    if m:
        return {"action": "mouse_text", "text": m.group("txt").strip()}
    m = re.fullmatch(r"(?:click|tap|select|focus|open|go to)(?:\s+on)?\s+(?:the\s+)?(search|address|url|message|name|email|password|comment|text)\s*(?:bar|box|field|input|area)", tl)
    if m:
        return {"action": "click_field", "kind": "address" if m.group(1) == "url" else m.group(1)}
    m = (re.fullmatch(r"(?:type|write|enter|put)\s+(?P<txt>.+?)\s+(?:in|into|on)\s+(?:the\s+)?search\s*(?:bar|box|field)", t, re.I)
         or re.fullmatch(r"search\s+(?:for\s+)?(?P<txt>.+?)\s+(?:in|on|using)\s+(?:the\s+)?search\s*(?:bar|box|field)", t, re.I))
    if m:
        return {"action": "search_in_bar", "text": m.group("txt").strip()}

    if re.fullmatch(r"(?:show|display)\s+(?:the\s+)?(?:numbers|numbered icons|labels|clickable items)|number (?:the )?(?:icons|items|buttons)", tl):
        return {"action": "show_marks"}
    if re.fullmatch(r"(?:hide|remove|clear)\s+(?:the\s+)?(?:numbers|labels|numbered icons)", tl):
        return {"action": "hide_marks"}
    m = re.fullmatch(rf"(?:(?P<d>double|right)\s+)?(?:click|tap|press|select|choose)\s+(?:on\s+)?(?:number\s+)?{NUM}", tl)
    if m and to_number(m.group("n")) is not None and (m.group(0).find("number") >= 0 or m.group("n").isdigit()):
        return {"action": "click_mark", "n": to_number(m.group("n")), "button": "right" if m.group("d") == "right" else "left",
                "double": m.group("d") == "double"}
    m = re.fullmatch(r"(?:(?P<d>double|right)\s+)?(?:click|tap|press|select|hit)(?:\s+on)?\s+(?:the\s+)?(?P<name>[\w ]+?)\s+(?:icon|button|symbol)", tl)
    if m:
        return {"action": "click_icon", "name": m.group("name").strip(), "button": "right" if m.group("d") == "right" else "left",
                "double": m.group("d") == "double"}
    m = (re.fullmatch(r"(?:learn|remember|teach you)\s+this(?:\s+icon|\s+button)?\s+as\s+(?P<name>.+?)(?:\s+(?:icon|button))?", tl)
         or re.fullmatch(r"(?:learn|remember)\s+(?P<name>.+?)\s+icon", tl))
    if m:
        return {"action": "learn_icon", "name": m.group("name").strip()}
    if re.fullmatch(r"(?:list|what)\s+(?:learned\s+|saved\s+)?icons(?:\s+do you know)?", tl):
        return {"action": "list_icons"}
    if re.fullmatch(r"(?:go|switch|turn|become)?\s*(?:to\s+)?(?:mini|small|compact)\s+(?:mode|bar|window)|shrink(?:\s+yourself)?|go small", tl):
        return {"action": "window_mode", "mode": "mini"}
    if re.fullmatch(r"(?:go|switch|turn|back)?\s*(?:to\s+)?(?:full|big|large|normal)\s+(?:mode|window)|expand(?:\s+yourself)?|go big|show (?:the )?(?:full|big) window", tl):
        return {"action": "window_mode", "mode": "full"}

    m = CLICK_TEXT_RE.match(t)
    if m:
        d = (m.group("d") or "").strip().lower()
        return {"action": "click_text", "text": m.group("txt").strip(),
                "button": "right" if d == "right" else "left", "double": d == "double"}
    m = TYPE_THIS_RE.match(t) or TYPE_THIS_IN_RE.match(t) or TYPE_MSG_RE.match(t) or TYPE_RE.match(t)
    if m:
        return {"action": "type", "text": m.group("txt")}
    m = SELECT_TEXT_RE.match(t)
    if m and tl not in KEY_PHRASES:
        return {"action": "select_text", "text": m.group("txt").strip()}
    m = PRESS_TEXT_RE.match(t)
    if m and tl not in KEY_PHRASES:
        return {"action": "click_text", "text": m.group("txt").strip(), "button": "left", "double": False}

    m = CLOSE_RE.match(t)
    if m:
        return {"action": "close_app", "app": m.group("app").strip()}
    m = OPEN_RE.match(t2)
    if m:
        return {"action": "open_app", "app": m.group("app").strip(), "browser": browser}

    return None


_PROTECTED = {"teach", "teach_again", "teach_replay", "assignment", "timetable_add", "search_in_bar", "kb_ask", "youtube_play", "youtube_search", "google", "whatsapp_message", "whatsapp_compose", "whatsapp_open",
              "whatsapp_call", "type", "doc_create", "spotify_play", "save_as", "youtube_search_enter", "browser_search"}
_SAFE_LEFT = {"open_app", "office_new", "keys", "click_text", "select_text", "file_menu", "settings_page", "volume", "brightness",
              "media", "scroll", "mouse_by", "mouse_pos", "mouse_text", "format", "select", "screenshot", "click",
              "close_app", "typing_stop", "whatsapp_nav", "send_key", "click_icon", "click_mark", "click_field",
              "open_edge", "open_youtube", "browser_nav"}
_STRONG_LEFT = {"type", "youtube_play", "youtube_search", "google", "whatsapp_open", "save_as",
                "whatsapp_status_add", "whatsapp_status_open", "whatsapp_channel", "whatsapp_first_chat",
                "youtube_first_video", "browser_first_link"}
_VERB = re.compile(
    r"^(?:please\s+)?(?:type|write|click|press|tap|select|highlight|open|close|save|search|find|play|scroll|go|bold|italic|italics|"
    r"underline|strike|copy|paste|undo|redo|new|start|stop|make|turn|set|take|read|message|call|send|video|voice|volume|"
    r"mute|pause|next|move|double|right|enter|name|rename|file|point|show|view|switch|calibrate|debug)\b", re.I)
_STRONG = re.compile(r"(?:\s*[,;]\s*|\s+)(?:and\s+then|and\s+after\s+that|then|after\s+that|next)\s+|\s*;\s*", re.I)
_WEAK = re.compile(r"\s*,\s*(?:and\s+)?|\s+and\s+", re.I)

_TRAILING_SEND = re.compile(
    r"\s*(?:,\s*)?(?:and\s+then|then|and)\s+(?P<c>send(?:\s+it|\s+this|\s+the\s+message)?|press\s+send|click\s+send|"
    r"press\s+enter|hit\s+enter|enter)\s*$", re.I)


def split_chain(text: str) -> list[str]:
    t = (text or "").strip()
    m = _TRAILING_SEND.search(t)
    if m and m.start() > 0:
        body = t[: m.start()].strip()
        first = parse(body)
        if first is not None and first["action"] == "type":
            return split_chain(body) + ["press enter" if "enter" in m.group("c").lower() else "send"]
    whole = parse(t)
    if whole is not None and whole["action"] in _PROTECTED:
        return [t]
    for rx, strong in ((_STRONG, True), (_WEAK, False)):
        for m in rx.finditer(t):
            left, right = t[: m.start()].strip(), t[m.end():].strip()
            if not left or not right or not _VERB.match(right):
                continue
            intent = parse(left)
            if intent is None:
                continue
            allowed = _SAFE_LEFT | (_STRONG_LEFT if strong else set())
            ok = intent["action"] in allowed or (intent["action"] == "save_as" and not intent.get("name"))
            if ok:
                return split_chain(left) + split_chain(right)
    return [t]