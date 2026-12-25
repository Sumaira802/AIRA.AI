"""Reads an assignment from a file (PDF, Word, text, photo / screenshot) or from the clipboard, offline."""
import subprocess
import sys
from pathlib import Path

CREATE_NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0
IMAGES = {".png", ".jpg", ".jpeg", ".bmp", ".gif", ".tif", ".tiff", ".webp"}


def read_file(path: str) -> str:
    p = Path(path)
    ext = p.suffix.lower()
    if not p.exists():
        raise ValueError(f"I can't find the file {p.name}.")
    if ext in (".txt", ".md", ".csv", ".log"):
        return p.read_text(encoding="utf-8", errors="ignore")
    if ext == ".docx":
        from docx import Document

        doc = Document(str(p))
        parts = [para.text for para in doc.paragraphs]
        for table in doc.tables:
            for row in table.rows:
                parts.append(" | ".join(cell.text.strip() for cell in row.cells))
        return "\n".join(parts)
    if ext == ".pdf":
        from pypdf import PdfReader

        text = "\n".join((page.extract_text() or "") for page in PdfReader(str(p)).pages).strip()
        if len(text) < 40:
            raise ValueError(f"{p.name} looks like scanned pages without text. Take a screenshot or photo of the pages and attach the pictures instead.")
        return text
    if ext in IMAGES:
        from ..actions import screen

        text = screen.ocr_file(str(p)).strip()
        if not text:
            raise ValueError(f"I could not read any text in the picture {p.name}. Try a clearer, straighter photo.")
        return text
    if ext in (".doc", ".ppt", ".pptx", ".xls", ".xlsx"):
        raise ValueError(f"{p.name}: please save it as .docx or .pdf first (File, Save As).")
    raise ValueError(f"I can't read {ext or 'this'} files yet. Use PDF, Word (.docx), text or a picture.")


def clipboard_text() -> str:
    """Whatever you copied (Ctrl+C) before saying 'do this assignment'."""
    if sys.platform != "win32":
        return ""
    out = subprocess.run(
        ["powershell", "-NoProfile", "-NonInteractive", "-Command",
         "[Console]::OutputEncoding=[Text.Encoding]::UTF8; Get-Clipboard -Raw"],
        capture_output=True, timeout=15, creationflags=CREATE_NO_WINDOW,
    )
    return out.stdout.decode("utf-8", "ignore").strip()
