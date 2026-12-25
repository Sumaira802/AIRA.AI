"""Search your own documents, offline: put PDF / Word / text files in  Documents\\AIRA\\knowledge,
say "index my documents", then "ask my documents about <topic>".
Simple word-weight search (TF-IDF). No internet, no vector database, no extra model."""
import json
import math
import re
from collections import Counter

from ..config import DOCS_DIR

KB_DIR = DOCS_DIR / "knowledge"
INDEX_FILE = DOCS_DIR / "knowledge_index.json"
STOP = set("the a an and or of to in on for with is are was were be been it this that as at by from about what which who how "
           "do does did you your my me we our not no yes can will would should could have has had".split())
_chunks: list[dict] = []
_idf: dict[str, float] = {}


def _tokens(text: str) -> list[str]:
    return [w for w in re.findall(r"[\w']+", text.lower()) if len(w) > 2 and w not in STOP]


def _read(path) -> str:
    ext = path.suffix.lower()
    if ext in (".txt", ".md", ".csv", ".log"):
        return path.read_text(encoding="utf-8", errors="ignore")
    if ext == ".pdf":
        from pypdf import PdfReader

        return "\n".join((page.extract_text() or "") for page in PdfReader(str(path)).pages)
    if ext == ".docx":
        from docx import Document

        return "\n".join(p.text for p in Document(str(path)).paragraphs)
    return ""


def _split(text: str, size: int = 110) -> list[str]:
    words = text.split()
    return [" ".join(words[i:i + size]) for i in range(0, len(words), size - 20)] if words else []


def _build(chunks: list[dict]) -> None:
    global _chunks, _idf
    _chunks = chunks
    df: Counter = Counter()
    for c in chunks:
        c["tf"] = Counter(_tokens(c["text"]))
        df.update(c["tf"].keys())
    n = max(1, len(chunks))
    _idf = {w: math.log(1 + n / d) for w, d in df.items()}


def index() -> tuple[bool, str]:
    KB_DIR.mkdir(parents=True, exist_ok=True)
    chunks, skipped = [], []
    files = [f for f in KB_DIR.rglob("*") if f.is_file()]
    for f in files:
        try:
            text = _read(f)
        except ImportError:
            skipped.append(f.name)
            continue
        except Exception:
            skipped.append(f.name)
            continue
        for piece in _split(text):
            chunks.append({"file": f.name, "text": piece})
    _build(chunks)
    INDEX_FILE.write_text(json.dumps([{"file": c["file"], "text": c["text"]} for c in chunks]), encoding="utf-8")
    if not files:
        return False, f"Put your PDF, Word or text files in {KB_DIR} first, then say index my documents."
    note = f" I could not read {len(skipped)} file(s); for PDFs run: pip install pypdf." if skipped else ""
    return True, f"Indexed {len(chunks)} passages from {len(files) - len(skipped)} files.{note}"


def _load() -> None:
    if not _chunks and INDEX_FILE.exists():
        try:
            _build(json.loads(INDEX_FILE.read_text(encoding="utf-8")))
        except Exception:
            pass


def search(query: str, top: int = 3) -> list[dict]:
    _load()
    q = _tokens(query)
    scored = []
    for c in _chunks:
        length = sum(c["tf"].values()) or 1
        score = sum(c["tf"].get(w, 0) * _idf.get(w, 0) for w in q) / math.sqrt(length)
        if score > 0:
            scored.append((score, c))
    scored.sort(key=lambda p: -p[0])
    return [c for _s, c in scored[:top]]


def ask(query: str) -> tuple[bool, str]:
    _load()
    if not _chunks:
        return False, "I haven't read any documents yet. Put files in Documents\\AIRA\\knowledge and say index my documents."
    hits = search(query)
    if not hits:
        return True, f"I couldn't find anything about {query} in your documents."
    from ..brain import llm

    context = "\n\n".join(f"[{h['file']}] {h['text']}" for h in hits)
    answer = llm.ask(f"Using only these notes, answer briefly.\n\nNOTES:\n{context}\n\nQUESTION: {query}")
    if answer:
        return True, f"{answer} (from {hits[0]['file']})"
    best = hits[0]
    return True, f"From {best['file']}: {best['text'][:260]}..."
