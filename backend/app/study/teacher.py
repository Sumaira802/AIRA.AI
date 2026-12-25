import re
import threading
import time
from pathlib import Path

from .. import database
from .. import languages as L
from ..brain import llm
from ..config import DOCS_DIR
from ..voice import tts
from ..ws.manager import hub
from . import board as B

_stop = threading.Event()
_lock = threading.Lock()

_WRITE = ["2x - 3 = 7", "2x = 7 + 3\n2x = 10", "x = 10 / 2\nx = 5", "Answer: x = 5"]
_SAY = [
    "We have to find the value of x. Let's solve it together.",
    "First we move minus three to the other side. It becomes plus three, so seven plus three is ten.",
    "Now we divide both sides by two, because two is multiplying x.",
    "So x is five. Let's check: two times five is ten, minus three is seven. Correct!",
]


def _example(lang: str | None = None) -> str:
    return "\n===\n".join(f"WRITE:\n{w}\nSAY:\n{s}" for w, s in zip(_WRITE, _SAY)) + "\n===\n"


RULES = """How a real teacher works:
- On the board she writes ONLY the practical working: the problem, equations, numbers, formulas, code, tables, values. Never sentences, never theory paragraphs.
- Her VOICE explains the reasoning and the theory: why we do each step, in 1 to 3 short natural sentences.
- One idea per step. The last step shows the final answer on one line that starts with: Answer:
- Maths: plain text only (x^2, sqrt(x), d/dx, 3/4). No LaTeX, no $ signs.
- Programming: write the code first, then a DRY RUN, one short line per step (i=0, sum=0 ...). Other practicals (physics, chemistry, statistics, electronics, accounting): the data, the formula, the substitution, the result with units.
Output EXACTLY in the format of the example and nothing else. The words WRITE and SAY are only labels: never write them inside the text. Separate steps with a line ===.
"""

PROMPT = """You are a friendly teacher at a whiteboard teaching ONE student, exactly like a teacher in a YouTube class.
{language}
{rules}Use 5 to 9 steps.
Example for the question "solve 2x - 3 = 7":
{example}
Now teach the student's question the same way. {language}

QUESTION: {question}
"""

AGAIN_PROMPT = """You are the same friendly teacher. The student did not understand {which}.
Explain it AGAIN in a much easier way, like to a 10 year old: very simple words, one small idea at a time, and a tiny easy example if it helps.
{language}
{rules}Use 2 to 5 short steps.
Example of the format (about another question):
{example}
THE ORIGINAL QUESTION: {question}
WHAT IS ON THE BOARD SO FAR:
{board}
THE PART TO EXPLAIN AGAIN:
{part}
"""

INTRO = "Okay, let's work this out together."
AGAIN_INTRO = "No problem, let me explain it again, more simply."

_LABEL = re.compile(r"(?im)^[ \t>*#\-]*\**[ \t]*(WRITE|SAY)[ \t]*\**[ \t]*:[ \t]*\**[ \t]*")
_WRITE_LABEL = re.compile(r"(?im)^[ \t>*#\-]*\**[ \t]*WRITE[ \t]*\**[ \t]*:")
_SAY_LABEL = re.compile(r"(?im)^[ \t>*#\-]*\**[ \t]*SAY[ \t]*\**[ \t]*:")
_SEP = re.compile(r"(?m)^[ \t]*={3,}[ \t]*(?:\n|$)")
_NOISE = re.compile(r"(?i)^\s*(?:step\s*\d*|dry\s*run|solution|explanation|board|write|say|output|code)\s*[:.)\-]?\s*$")

OLLAMA_RESTART_MSG = "Ollama is not responding right now. Please restart Ollama and try again (restart again)."
GIBBERISH_MSG = "I could not recognize this topic. Please send again with proper name."

_SHORT_TECH_ALLOW = {
    "ai", "ml", "dl", "nlp", "os", "db", "sql", "api", "cpu", "gpu", "ram",
    "tcp", "udp", "dns", "http", "url", "oop", "dsa", "gui", "cli", "ide",
    "css", "xml", "json", "php", "go", "c", "c++", "r", "pi", "gcd", "lcm",
}

_KEYBOARD_ROWS = ("qwertyuiop", "asdfghjkl", "zxcvbnm", "qazwsxedcrfvtgbYHNUJMIKOLP".lower())


def _is_keyboard_mash(tok: str) -> bool:
    low = tok.lower()
    if len(low) < 4:
        return False
    # Repeated 2-char chunk like "swdede", "abab", "dedede"
    if re.fullmatch(r"([a-z]{2})\1{1,}", low):
        return True
    # Substring match against keyboard rows (length >= 4)
    for row in ("qwertyuiop", "asdfghjkl", "zxcvbnm"):
        for i in range(len(row) - 3):
            if row[i:i + 4] in low:
                return True
    # Adjacent-key walk on QWERTY
    adjacent_hits = 0
    for a, b in zip(low, low[1:]):
        if a == b:
            adjacent_hits += 1
            continue
        for row in ("qwertyuiop", "asdfghjkl", "zxcvbnm"):
            ia, ib = row.find(a), row.find(b)
            if ia != -1 and ib != -1 and abs(ia - ib) == 1:
                adjacent_hits += 1
                break
    return len(low) >= 6 and (adjacent_hits / (len(low) - 1)) >= 0.75


def is_gibberish_question(question: str) -> bool:
    q = (question or "").strip()
    if not q:
        return True
    # Math equations, expressions, or non-Latin scripts are allowed through
    if re.search(r"[0-9=+\-*/^<>?]|[\u0600-\u06FF\u0590-\u05FF]", q):
        return False

    tokens = re.findall(r"[A-Za-z]+", q)
    if not tokens:
        return True

    vowels = set("aeiouAEIOU")
    bad_tokens = 0
    for tok in tokens:
        low = tok.lower()
        if low in _SHORT_TECH_ALLOW:
            continue
        has_vowel = any(ch in vowels for ch in low)
        repeated = bool(re.search(r"(.)\1{2,}", low))
        mash = _is_keyboard_mash(low)
        no_vowel_long = (len(low) >= 2 and not has_vowel)
        # Weird mid-word uppercase like "sWdEdEw"
        mixed_weird = len(low) >= 4 and any(ch.isupper() for ch in tok[1:]) and not tok.isupper()
        if mash or no_vowel_long or repeated or mixed_weird:
            bad_tokens += 1

    if len(tokens) == 1:
        t = tokens[0]
        if len(t) <= 3 and t.lower() not in _SHORT_TECH_ALLOW:
            return True
        return bad_tokens == 1
    return bad_tokens == len(tokens)


def _is_ollama_error(text: str) -> bool:
    low = (text or "").lower()
    return any(
        k in low
        for k in (
            "ollama",
            "connection refused",
            "connecterror",
            "failed to connect",
            "timed out",
            "timeout",
            "winerror 10061",
            "11434",
            "model not found",
        )
    )


def _clean_write(text: str) -> str:
    lines = []
    for ln in text.replace("```python", "").replace("```", "").splitlines():
        ln = re.sub(r"(?i)^\s*(?:WRITE|SAY)\s*:\s*", "", ln).replace("**", "").replace("`", "").rstrip()
        if ln.strip() and not _NOISE.match(ln) and not re.fullmatch(r"\s*={3,}\s*", ln):
            lines.append(ln)
    return "\n".join(lines)


def _clean_say(text: str) -> str:
    text = re.sub(r"(?i)\b(?:WRITE|SAY)\s*:", " ", text)
    text = re.sub(r"={3,}", " ", text).replace("**", "").replace("`", "")
    return re.sub(r"\s+", " ", text).strip()


def _is_code(write: str) -> bool:
    return sum(
        1
        for ln in write.splitlines()
        if re.match(
            r"^\s{4,}\S|^\s*(def|for|while|if|class|print|return|int|void|#include|end for|end if)\b",
            ln,
        )
    ) >= 2


def _parse_block(block: str) -> list[dict]:
    matches = list(_LABEL.finditer(block))
    if not matches:
        say = _clean_say(block)
        return [{"write": "", "say": say, "code": False}] if say else []
    steps, cur = [], {"write": [], "say": []}
    for idx, m in enumerate(matches):
        end = matches[idx + 1].start() if idx + 1 < len(matches) else len(block)
        body = block[m.end():end]
        if m.group(1).upper() == "WRITE":
            if cur["say"]:
                steps.append(cur)
                cur = {"write": [], "say": []}
            cur["write"].append(body)
        else:
            cur["say"].append(body)
    steps.append(cur)
    out = []
    for s in steps:
        write, say = _clean_write("\n".join(s["write"])), _clean_say(" ".join(s["say"]))
        if write or say:
            out.append({"write": write, "say": say, "code": _is_code(write)})
    return out


def iter_blocks(chunks):
    buf = ""
    for chunk in chunks:
        buf += chunk
        while True:
            say = _SAY_LABEL.search(buf)
            if not say:
                break
            cands = [m for m in (_WRITE_LABEL.search(buf, say.end()), _SEP.search(buf, say.end())) if m]
            if not cands:
                break
            nxt = min(cands, key=lambda m: m.start())
            resume = nxt.end() if nxt.re is _SEP else nxt.start()
            block, buf = buf[: nxt.start()], buf[resume:]
            yield from _parse_block(block)
    yield from _parse_block(buf)


def is_running() -> bool:
    return _lock.locked()


def _begin(target, args) -> tuple[bool, str]:
    ok, msg = llm.status()
    if not ok:
        if _is_ollama_error(msg) or not msg:
            return False, OLLAMA_RESTART_MSG
        return False, f"{msg} (restart again)"
    if not _lock.acquire(blocking=False):
        stop()
        if not _lock.acquire(timeout=10):
            return False, "I could not stop the previous lesson. Please try again."
    _stop.clear()
    threading.Thread(target=target, args=args, daemon=True).start()
    return True, "Okay, watch the board."


def start(question: str, lang: str | None = None) -> tuple[bool, str]:
    if is_gibberish_question(question):
        return False, GIBBERISH_MSG
    return _begin(_run, (question, "english"))


def again(step: int, from_here: bool) -> tuple[bool, str]:
    steps = B.BOARD["steps"]
    if not steps:
        return False, "The board is empty. Ask a question first."
    step = max(1, min(step, len(steps)))
    return _begin(_run_again, (step, from_here))


def replay() -> tuple[bool, str]:
    if not B.BOARD["steps"]:
        return False, "There is no lesson to repeat. Ask a question first."
    ok, msg = _begin(_run_replay, ())
    return ok, "Okay, I will explain everything again from the start." if ok else msg


def stop() -> None:
    _stop.set()
    llm.abort()
    tts.cancel()


def _guarded(stream):
    for chunk in stream:
        if _stop.is_set():
            return
        yield chunk


def _pause(seconds: float) -> None:
    end = time.time() + seconds
    while time.time() < end and not _stop.is_set():
        time.sleep(0.1)


def _speak_step(step: dict, culture: str = "en") -> None:
    started = time.time()
    if step["say"] and tts.can_speak("en"):
        tts.speak(step["say"], limit=600, lang="en")
        tts.wait_idle(120)
    _pause(max(1.2, min(10.0, len(step["say"]) / 20)) - (time.time() - started))


def _teach_stream(prompt: str, culture: str = "en", again_of: int | None = None) -> int:
    n = 0
    base = len(B.BOARD["steps"])
    for step in iter_blocks(_guarded(llm.stream(prompt, num_predict=1300, temperature=0.3))):
        if _stop.is_set():
            break
        n += 1
        step["i"] = base + n
        if again_of:
            step["again_of"] = again_of
        B.BOARD["steps"].append(step)
        B.emit_board("step", **step)
        _speak_step(step, culture)
    return n


def _finish(n: int, error_ok: bool = True) -> None:
    if n == 0 and not _stop.is_set():
        ok, _ = llm.status()
        msg = OLLAMA_RESTART_MSG if not ok else "The AI did not answer. Please restart Ollama and try again (restart again)."
        B.emit_board("error", text=msg)


def _run(question: str, lang: str | None) -> None:
    try:
        B.BOARD.update(title=question, language="english", steps=[], running=True)
        B.emit_board("clear", title=question, language="english")
        if is_gibberish_question(question):
            B.emit_board("error", text=GIBBERISH_MSG)
            return
        if tts.can_speak("en"):
            tts.speak(INTRO, lang="en")
        prompt = PROMPT.format(
            language=L.instruction("english"),
            rules=RULES,
            example=_example("english"),
            question=question,
        )
        _finish(_teach_stream(prompt, "en"))
    except RuntimeError as exc:
        if not _stop.is_set():
            msg = str(exc)
            B.emit_board("error", text=OLLAMA_RESTART_MSG if _is_ollama_error(msg) else msg)
    except Exception as exc:
        if not _stop.is_set():
            msg = str(exc)
            B.emit_board("error", text=OLLAMA_RESTART_MSG if _is_ollama_error(msg) else f"Something went wrong: {exc}")
    finally:
        B.BOARD["running"] = False
        B.emit_board("done", stopped=_stop.is_set())
        _lock.release()


def _board_text(steps: list[dict]) -> str:
    return "\n".join(f"Step {s['i']}: " + " / ".join(s["write"].splitlines()) for s in steps)[:2500]


def _run_again(step: int, from_here: bool) -> None:
    try:
        steps = list(B.BOARD["steps"])
        part = steps[step - 1:] if from_here else steps[step - 1: step]
        which = f"steps {step} to {len(steps)}" if from_here else f"step {step}"
        B.BOARD["running"] = True
        B.emit_board("resume")
        if tts.can_speak("en"):
            tts.speak(AGAIN_INTRO, lang="en")
        prompt = AGAIN_PROMPT.format(
            which=which,
            language=L.instruction("english"),
            rules=RULES,
            example=_example("english"),
            question=B.BOARD["title"],
            board=_board_text(steps),
            part=_board_text(part),
        )
        _finish(_teach_stream(prompt, "en", again_of=step))
    except RuntimeError as exc:
        if not _stop.is_set():
            msg = str(exc)
            B.emit_board("error", text=OLLAMA_RESTART_MSG if _is_ollama_error(msg) else msg)
    except Exception as exc:
        if not _stop.is_set():
            msg = str(exc)
            B.emit_board("error", text=OLLAMA_RESTART_MSG if _is_ollama_error(msg) else f"Something went wrong: {exc}")
    finally:
        B.BOARD["running"] = False
        B.emit_board("done", stopped=_stop.is_set())
        _lock.release()


def _run_replay() -> None:
    saved = list(B.BOARD["steps"])
    try:
        B.BOARD.update(steps=[], running=True)
        B.emit_board("clear", title=B.BOARD["title"], language="english")
        for step in saved:
            if _stop.is_set():
                break
            B.BOARD["steps"].append(step)
            B.emit_board("step", **step)
            _speak_step(step, "en")
    except Exception as exc:
        B.emit_board("error", text=f"Something went wrong: {exc}")
    finally:
        B.BOARD["steps"] = saved
        B.BOARD["running"] = False
        B.emit_board("done", stopped=_stop.is_set())
        _lock.release()


def export_docx() -> tuple[bool, str]:
    from ..actions import document
    from . import docx_builder

    steps = B.BOARD["steps"]
    if not steps:
        return False, "The board is empty. Ask a question first."
    md = [f"# {B.BOARD['title'][:80]}"]
    for s in steps:
        md.append(f"## Step {s['i']}")
        if s["code"]:
            md += ["```", s["write"], "```"]
        elif s["write"]:
            md += [ln for ln in s["write"].splitlines() if ln.strip()]
            md.append("")
        if s["say"]:
            md.append(f"*{s['say']}*")
    stamp = time.strftime("%Y%m%d_%H%M%S")
    path = DOCS_DIR / f"Lesson_{stamp}.docx"
    docx_builder.build("\n".join(md), {"student": "", "title": B.BOARD["title"]}, "english", path)
    B.LAST_OUTPUTS.add(str(path))
    database.add_document_history(str(path), B.BOARD["title"][:80], "lesson", "english")
    document.open_path(Path(path))
    return True, str(path)