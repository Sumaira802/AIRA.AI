"""Assignment helper: reads the assignment (file, photo, pasted text or clipboard), the local AI writes the answer,
and AIRA builds a properly formatted Word document, then opens it.
Normal mode : the finished, fully formatted document opens when it is ready.
Live mode   : AIRA sets up the page first (border, fonts, your details), opens Word or WPS, and types the answer
              in front of you WHILE the AI is still writing it, and says what it is writing.
Everything runs on this laptop."""
import os
import queue
import re
import sys
import threading
import time
from pathlib import Path

from .. import database
from .. import languages as L
from ..brain import llm
from ..database import get_setting
from ..state import state
from ..voice import tts
from . import board as B
from . import docx_builder, readers, teacher

_lock = threading.Lock()
_stop = threading.Event()
ATTACHMENTS: list[str] = []
LENGTH_WORDS = {"short": 350, "medium": 650, "long": 1000}
STOPPED_MSG = "You stopped your assignment."

PROMPT = """You are a hardworking university student writing your assignment. Write the complete answer.
{language}
Length: about {words} words in total. Do not write much more.
Write ONLY in Markdown, in exactly this style:
- first line: '# ' and the assignment title
- '## ' for main sections, '### ' for sub sections, short clear paragraphs
- '- ' for bullet points, '1. ' for numbered steps, **bold** for key terms
- tables with | pipes, program code inside ``` fences
Structure: Introduction, one section for every question or task in the assignment, Conclusion, References (only real, well-known books or sites).
Be correct, clear and in your own words. Do not write the student's name, roll number or date (they are added separately). No text before the title.
{extra}
ASSIGNMENT:
{assignment}
"""

SAY = {
    "english": {"setup": "I am setting up the page, the border and your details first.", "heading": "Now I am writing {h}.",
                "ready": "Your assignment is ready. I saved it in {f}."},
    "roman urdu": {"setup": "Pehle main page, border aur aap ki details set kar rahi hoon.", "heading": "Ab main {h} likh rahi hoon.",
                   "ready": "Aap ki assignment tayyar hai. Maine isay {f} mein save kar diya hai."},
    "roman hindi": {"setup": "Pehle main page, border aur aap ki details set kar rahi hoon.", "heading": "Ab main {h} likh rahi hoon.",
                    "ready": "Aap ka assignment tayyar hai. Maine ise {f} mein save kar diya hai."},
    "urdu": {"setup": "پہلے میں صفحہ، بارڈر اور آپ کی تفصیلات تیار کر رہی ہوں۔", "heading": "اب میں {h} لکھ رہی ہوں۔",
             "ready": "آپ کی اسائنمنٹ تیار ہے۔ میں نے اسے {f} میں محفوظ کر دیا ہے۔"},
    "hindi": {"setup": "पहले मैं पेज, बॉर्डर और आपकी जानकारी तैयार कर रही हूँ।", "heading": "अब मैं {h} लिख रही हूँ।",
              "ready": "आपका असाइनमेंट तैयार है। मैंने इसे {f} में सेव कर दिया है।"},
}


def has_invalid_topic(paths: list[str], text: str, instruction: str, opts: dict) -> bool:
    """Rejects gibberish topics when no files are attached; leaves file-based assignments untouched."""
    if paths:
        return False
    topic = str(opts.get("topic") or "").strip()
    body = text.strip()
    instr = instruction.strip()
    candidate = topic or body or instr
    if not candidate:
        return False
    return teacher.is_gibberish_question(candidate)


def _is_user_abort(exc: BaseException) -> bool:
    if _stop.is_set():
        return True
    low = str(exc).lower()
    return any(
        k in low
        for k in (
            "stopped",
            "10053",
            "aborted by the software in your host machine",
            "connection aborted",
            "winerror 10053",
        )
    )


def parse_info(text: str) -> dict:
    """Roll number, teacher, university and course, if you mentioned them in your message."""
    info: dict[str, str] = {}

    def grab(pattern: str, key: str):
        m = re.search(pattern, text, re.I)
        if m and m.group(1).strip(" .,;:-"):
            info[key] = m.group(1).strip(" .,;:-")

    grab(r"roll\s*(?:no\.?|number|#)?\s*(?:is|:|-)?\s*([A-Za-z0-9][\w\-/]*)", "roll")
    grab(r"(?:teacher|instructor|professor|lecturer)\s*(?:name)?\s*(?:is|:|-)?\s*([A-Za-z][A-Za-z .']+?)(?=,|\.|;| roll| university| course| subject|$)", "teacher")
    grab(r"(?:university|college|institute)\s*(?:name)?\s*(?:is|:|-)?\s*([A-Za-z][A-Za-z .&']+?)(?=,|\.|;| roll| teacher| course| subject|$)", "university")
    grab(r"(?:course|subject)\s*(?:name)?\s*(?:is|:|-)?\s*([A-Za-z0-9][A-Za-z0-9 .&']+?)(?=,|\.|;| roll| teacher| university|$)", "course")
    return info


def target_words(instruction: str, opts: dict) -> int:
    m = re.search(r"(\d{2,4})\s*words?", instruction, re.I)
    if m:
        return max(150, min(2500, int(m.group(1))))
    m = re.search(r"(\d{1,2})\s*pages?", instruction, re.I)
    if m:
        return max(250, min(2500, int(m.group(1)) * 300))
    return LENGTH_WORDS.get(str(opts.get("length") or "medium"), 650)


def pick_folder(text: str, chosen: str | None) -> Path:
    if chosen:
        return Path(chosen)
    home = Path.home()
    m = re.search(r"\b(?:in|to|on)\s+(?:my\s+|the\s+)?(desktop|documents|downloads)\b", text, re.I)
    return home / (m.group(1).capitalize() if m else "Downloads")


def _unique(path: Path) -> Path:
    n, p = 1, path
    while p.exists():
        n += 1
        p = path.with_name(f"{path.stem} ({n}){path.suffix}")
    return p


def _slug(title: str) -> str:
    s = re.sub(r"[^\w\- ]+", "", title, flags=re.UNICODE).strip().replace(" ", "_")
    return (s or "Assignment")[:50]


def is_running() -> bool:
    return _lock.locked()


def stop() -> None:
    _stop.set()
    llm.abort()
    tts.cancel()


def start(paths: list[str], text: str, instruction: str, opts: dict) -> tuple[bool, str]:
    if has_invalid_topic(paths, text, instruction, opts):
        return False, teacher.GIBBERISH_MSG
    ok, msg = llm.status()
    if not ok:
        if "restart" not in msg.lower():
            return False, teacher.OLLAMA_RESTART_MSG
        return False, msg
    if not _lock.acquire(blocking=False):
        return False, "I am already working on an assignment."
    _stop.clear()
    threading.Thread(target=_run, args=(paths, text, instruction, opts), daemon=True).start()
    return True, "Okay, I am working on your assignment. Watch the Study tab."


def _open(path: Path) -> None:
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]


# ------------------------------------------------------------------ the AI writes (in the background)
def _produce(prompt: str, num_predict: int, out: "queue.Queue", collected: list[str], emit) -> None:
    """Runs the AI and puts every finished Markdown block into the queue as soon as it is complete."""
    inc = docx_builder.IncrementalMarkdown()
    started, last, head, decided = time.time(), 0, "", False
    try:
        for piece in llm.stream(prompt, num_predict=num_predict, temperature=0.4):
            if _stop.is_set():
                break
            if not decided:                              # some models wrap the whole answer in a ```markdown fence
                head += piece
                if len(head) < 14 and "\n" not in head:
                    continue
                piece, head, decided = re.sub(r"^\s*```(?:markdown|md)?[ \t]*\n", "", head), "", True
            collected.append(piece)
            for block in inc.feed(piece):
                out.put(block)
            words = int(sum(len(c) for c in collected) / 6)
            if words - last >= 50:
                last = words
                per_min = int(words / max((time.time() - started) / 60, 0.1))
                tail = "".join(collected)[-140:].replace("\n", " ")
                emit("writing", f"Writing the answer... {words} words ({per_min} words per minute)", preview=tail)
        for block in inc.finish():
            out.put(block)
        out.put(None)
    except Exception as exc:
        if _is_user_abort(exc):
            out.put(None)
        else:
            out.put(exc)


def _next(blocks: "queue.Queue", collected: list[str], emit, t0: float):
    """Waits for the next block, but wakes up every second so Stop works at once and the screen shows the time."""
    while True:
        try:
            return blocks.get(timeout=1.0)
        except queue.Empty:
            if _stop.is_set():
                raise ValueError(STOPPED_MSG)
            waited = int(time.time() - t0)
            if not collected and waited % 5 == 0:
                emit("thinking", f"The AI is thinking... {waited} s (the first time it loads, this takes longer)")


def _clean(md: str) -> str:
    md = md.strip()
    md = re.sub(r"\n```\s*$", "", md)
    if "#" in md and not md.lstrip().startswith("#"):
        md = md[md.index("#"):]
    return md


def _say(lang: str | None, name: str, **fmt) -> None:
    table = SAY.get(lang or "english", SAY["english"])
    culture = L.voice_culture(lang if lang in SAY else "english")
    if tts.can_speak(culture):
        tts.speak(table[name].format(**fmt), limit=300, lang=culture)


# ------------------------------------------------------------------ main job
def _run(paths: list[str], text: str, instruction: str, opts: dict) -> None:
    emit = B.emit_study
    try:
        emit("reading", "Reading the assignment...")
        parts = [readers.read_file(p) for p in paths]
        for p in paths:                                   # a document that was received is remembered too
            database.add_document_history(p, Path(p).name, "received")
        if text.strip():
            parts.append(text.strip())
        topic = str(opts.get("topic") or "").strip()
        if not parts and topic:                           # no file needed: the topic alone is enough
            parts.append(f"Write a complete assignment about this topic: {topic}")
        if not parts and not instruction.strip():
            clip = readers.clipboard_text()               # "do this assignment" by voice: use what was copied
            if clip:
                parts.append(clip)
        if not parts and len(instruction.strip()) >= 8:   # "write an assignment on cloud computing"
            parts.append(f"Write a complete assignment about this topic: {instruction.strip()}")
        source = "\n\n".join(parts).strip()
        if len(source) < 15:
            raise ValueError("I need a topic. Type it (for example: cloud computing), or attach a file, or paste the assignment text.")

        spoken_lang, instruction = L.detect(instruction)
        lang = opts.get("language") if opts.get("language") not in (None, "", "auto") else spoken_lang
        if lang is None:
            setting = get_setting("answer_language")
            lang = None if setting == "auto" else setting
        info = parse_info(instruction)
        for key in ("roll", "teacher", "university", "course"):
            if str(opts.get(key) or "").strip():
                info[key] = str(opts[key]).strip()
        info["student"] = str(opts.get("student") or state.user_name or "").strip()

        words = target_words(instruction, opts)
        extra = f"Extra instructions from the student: {instruction}\n" if instruction.strip() else ""
        prompt = PROMPT.format(language=L.instruction(lang), words=words, extra=extra, assignment=source[:6000])
        folder = pick_folder(instruction, opts.get("save_dir"))
        folder.mkdir(parents=True, exist_ok=True)
        live = bool(opts.get("live"))

        emit("thinking", "The AI is thinking... (the first time it can take a minute while the AI loads)")
        blocks: "queue.Queue" = queue.Queue()
        collected: list[str] = []
        producer = threading.Thread(target=_produce, args=(prompt, int(words * 1.7) + 250, blocks, collected, emit), daemon=True)
        producer.start()

        path = None
        t0 = time.time()
        if live:
            try:
                path = _live(blocks, collected, info, lang, folder, emit, t0)
            except _LiveFailed as exc:                   # still deliver the document, just not typed live
                if _stop.is_set():
                    raise ValueError(STOPPED_MSG)
                emit("writing", f"Live typing did not work ({exc}). Finishing the document normally...")
                if exc.path is not None:
                    exc.path.unlink(missing_ok=True)     # remove the empty page that was prepared
        if path is None:
            while True:
                item = _next(blocks, collected, emit, t0)
                if item is None:
                    break
                if isinstance(item, Exception):
                    raise item
            producer.join()
            if _stop.is_set():
                raise ValueError(STOPPED_MSG)
            md = _clean("".join(collected))
            if len(md.split()) < 40:
                raise ValueError("The AI wrote too little. Try a bigger model in Settings (for example qwen2.5:7b).")
            title, _ = docx_builder.split_title(md)
            path = _unique(folder / f"{_slug(title)}.docx")
            emit("building", "Formatting the document...")
            docx_builder.build(md, info, lang, path)
            B.LAST_OUTPUTS.add(str(path))
            _open(path)
        database.add_document_history(str(path), docx_builder.split_title(_clean("".join(collected)))[0] or path.stem,
                                      "generated", lang or "")
        emit("done", str(path))
        _say(lang, "ready", f=folder.name)
    except ValueError as exc:
        emit("error", STOPPED_MSG if _is_user_abort(exc) else str(exc))
    except RuntimeError as exc:
        if _is_user_abort(exc):
            emit("error", STOPPED_MSG)
        else:
            msg = str(exc)
            emit("error", teacher.OLLAMA_RESTART_MSG if teacher._is_ollama_error(msg) else msg)
    except Exception as exc:
        if _is_user_abort(exc):
            emit("error", STOPPED_MSG)
        else:
            msg = str(exc)
            emit("error", teacher.OLLAMA_RESTART_MSG if teacher._is_ollama_error(msg) else f"Something went wrong: {exc}")
    finally:
        ATTACHMENTS.clear()
        _lock.release()


# ------------------------------------------------------------------ typing it live in Word / WPS
class _LiveFailed(Exception):
    def __init__(self, message: str, path: Path | None = None):
        super().__init__(message)
        self.path = path


def _doc_match(path: Path):
    stem = path.stem.lower()[:12]
    return lambda t: stem in t or "wps" in t or " - word" in t or t.endswith("word")


def _window_ok(path: Path) -> bool:
    from ..actions import keyboard

    t = keyboard.foreground_title().lower()
    return "aira.ai" not in t and _doc_match(path)(t)


def _bring_forward(path: Path, seconds: float) -> bool:
    from ..actions import keyboard

    end = time.time() + seconds
    while time.time() < end and not _stop.is_set():
        if _window_ok(path):
            return True
        hwnd = keyboard.find_window(_doc_match(path))
        if hwnd:
            keyboard.focus_window(hwnd)
        time.sleep(0.6)
    return _window_ok(path)


def _type_inline(text: str) -> None:
    from ..actions import keyboard

    text = re.sub(r"`([^`]+)`", r"\1", text)
    text = re.sub(r"(?<!\*)\*([^*\s][^*]*?)\*(?!\*)", r"\1", text)
    for i, part in enumerate(text.split("**")):
        if i % 2 == 1:
            keyboard.press("ctrl", "b")
        if part:
            keyboard.type_text(part, delay=0.006)
        if i % 2 == 1:
            keyboard.press("ctrl", "b")


def _type_block(b: dict, lang: str | None) -> None:
    from ..actions import keyboard

    t = b["type"]
    if t == "h":
        if b["level"] <= 2:
            _say(lang, "heading", h=b["text"])
        keyboard.press("ctrl", "alt", "1" if b["level"] <= 2 else "2")
        keyboard.type_text(b["text"], delay=0.006)
    elif t == "p":
        _type_inline(b["text"])
    elif t == "bullet":
        keyboard.type_text("\u2022 ", delay=0.006)
        _type_inline(b["text"])
    elif t == "number":
        keyboard.type_text(f"({b['n']}) ", delay=0.006)
        _type_inline(b["text"])
    elif t == "code":
        for line in b["lines"]:
            keyboard.type_text("    " + line + "\n", delay=0.004)
        return
    elif t == "table":
        for row in b["rows"]:
            keyboard.type_text(" | ".join(row) + "\n", delay=0.004)
        return
    keyboard.press("enter")


def _live(blocks: "queue.Queue", collected: list[str], info: dict, lang: str | None, folder: Path, emit, t0: float) -> Path:
    """The page is prepared first, Word opens, then the answer is typed as the AI writes it."""
    from ..actions import keyboard

    title = None
    first = None
    while True:                                         # wait for the title line (a few seconds)
        item = _next(blocks, collected, emit, t0)
        if isinstance(item, Exception):
            raise item
        if item is None:
            break
        if item["type"] == "h" and title is None:
            title = item["text"]
            break
        if first is None and item["type"] != "h":
            first = item
    if title is None:
        title = "Assignment"
    path = _unique(folder / f"{_slug(title)}.docx")
    emit("building", "Setting up the page, border, fonts and your details...")
    _say(lang, "setup")
    docx_builder.build(f"# {title}", info, lang, path, with_body=False)
    B.LAST_OUTPUTS.add(str(path))

    _open(path)
    emit("typing", "Opening Word or WPS and bringing it to the front...")
    if not _bring_forward(path, 40):
        raise _LiveFailed("I could not bring the document window to the front", path)
    time.sleep(2.0)
    keyboard.press("ctrl", "end")
    emit("typing", "Typing your assignment now. Please do not touch the keyboard.")
    typed = 0
    pending = [first] if first else []
    done = False
    while not done and not _stop.is_set():
        item = pending.pop(0) if pending else _next(blocks, collected, emit, t0)
        if item is None:
            done = True
            continue
        if isinstance(item, Exception):
            raise item
        if item["type"] == "code" and not any(x.strip() for x in item["lines"]):
            continue
        if not _window_ok(path) and not _bring_forward(path, 10):
            raise _LiveFailed("another window came in front while typing", path)
        _type_block(item, lang)
        typed += 1
        if typed % 4 == 0:
            emit("typing", f"Typing... {typed} parts written")
    keyboard.press("ctrl", "s")
    time.sleep(1.5)
    return path