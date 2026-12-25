import os
import re
import sys
from datetime import datetime
from pathlib import Path

from ..config import DOCS_DIR


class DictationSession:
    def __init__(self, title: str | None = None):
        self.title = (title or "").strip() or "Untitled"
        self.blocks: list[tuple[str, str]] = []   # (kind, text) kind: p | h | b
        self.current = ""

    def add_text(self, text: str):
        self.current = (self.current + " " + text).strip()

    def new_paragraph(self):
        if self.current:
            self.blocks.append(("p", self.current))
            self.current = ""

    def add_heading(self, text: str):
        self.new_paragraph()
        self.blocks.append(("h", text))

    def add_bullet(self, text: str):
        self.new_paragraph()
        self.blocks.append(("b", text))

    def all_blocks(self):
        self.new_paragraph()
        return self.blocks


def _safe_name(title: str) -> str:
    name = re.sub(r"[^\w\- ]+", "", title, flags=re.UNICODE).strip().replace(" ", "_")
    return name or "document"


def _is_rtl(text: str) -> bool:
    return any("\u0600" <= c <= "\u06ff" for c in text)


def _add_paragraph(doc, text: str, style: str | None = None):
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml import OxmlElement

    p = doc.add_paragraph(text, style=style) if style else doc.add_paragraph(text)
    if _is_rtl(text):
        p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
        p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
        for run in p.runs:
            run._r.get_or_add_rPr().append(OxmlElement("w:rtl"))
    return p


def save(session: DictationSession) -> Path:
    stamp = datetime.now().strftime("%Y%m%d_%H%M%S")
    base = f"{_safe_name(session.title)}_{stamp}"
    blocks = session.all_blocks()
    try:
        from docx import Document

        doc = Document()
        if session.title != "Untitled":
            doc.add_heading(session.title, 0)
        for kind, text in blocks:
            if kind == "h":
                doc.add_heading(text, level=1)
            elif kind == "b":
                _add_paragraph(doc, text, "List Bullet")
            else:
                _add_paragraph(doc, text)
        path = DOCS_DIR / f"{base}.docx"
        doc.save(str(path))
    except ImportError:
        lines = [session.title, ""] if session.title != "Untitled" else []
        for kind, text in blocks:
            lines.append(("- " + text) if kind == "b" else text)
            lines.append("")
        path = DOCS_DIR / f"{base}.txt"
        path.write_text("\n".join(lines), encoding="utf-8")
    from .. import database

    database.add_document_history(str(path), session.title if session.title != "Untitled" else path.stem, "dictation")
    return path


def open_path(path: Path):
    if sys.platform == "win32":
        os.startfile(str(path))  # type: ignore[attr-defined]


def list_documents() -> list[dict]:
    files = [f for f in DOCS_DIR.iterdir() if f.is_file()]
    files.sort(key=lambda f: f.stat().st_mtime, reverse=True)
    return [
        {
            "name": f.name,
            "size": f.stat().st_size,
            "modified": datetime.fromtimestamp(f.stat().st_mtime).isoformat(timespec="seconds"),
        }
        for f in files
    ]
