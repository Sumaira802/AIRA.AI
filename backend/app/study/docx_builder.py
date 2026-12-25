"""Builds a properly formatted Word (.docx) assignment from Markdown text.
A4, 1 inch margins, Times New Roman 12, justified, 1.5 line spacing, page border, page numbers,
title + student information block (blank lines are left for what you did not give), headings, bullets,
numbered lists, tables and code blocks. Works for right-to-left (Urdu, Arabic) and Chinese / Japanese text too."""
import re
from datetime import date
from pathlib import Path

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Mm, Pt, RGBColor

from .. import languages as L

BLANK = "________________________"
FONT = "Times New Roman"
EAST_ASIAN = {"chinese": "SimSun", "japanese": "MS Mincho", "korean": "Malgun Gothic"}
COMPLEX = {"urdu": ("Urdu Typesetting", 16), "arabic": ("Arial", 13), "persian": ("Arial", 13),
           "pashto": ("Arial", 13), "sindhi": ("Arial", 13), "hebrew": ("Arial", 13)}


# ------------------------------------------------------------------ small helpers
def _fonts(rpr, name: str, east_asia: str | None = None):
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for attr in ("w:ascii", "w:hAnsi", "w:cs"):
        rf.set(qn(attr), name)
    if east_asia:
        rf.set(qn("w:eastAsia"), east_asia)


def _cs(rpr, size: float, bold: bool | None = None):
    """Size and bold for 'complex script' text (Urdu, Arabic, Hebrew...), which Word sizes separately."""
    for tag, val in (("w:szCs", str(int(size * 2))),) + ((("w:bCs", "1"),) if bold else ()):
        el = rpr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr.append(el)
        el.set(qn("w:val"), val)


def _style_font(style, name, size, bold=None, italic=None, color=None, east_asia=None):
    style.font.name = name
    style.font.size = Pt(size)
    if bold is not None:
        style.font.bold = bold
    if italic is not None:
        style.font.italic = italic
    if color is not None:
        style.font.color.rgb = color
    rpr = style.element.get_or_add_rPr()
    _cs(rpr, size, bold)
    _fonts(rpr, name, east_asia)
    rf = rpr.find(qn("w:rFonts"))
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):   # theme fonts would override ours
        if rf.get(qn(attr)) is not None:
            del rf.attrib[qn(attr)]
    color = rpr.find(qn("w:color"))
    if color is not None:
        for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
            if color.get(qn(attr)) is not None:
                del color.attrib[qn(attr)]


def _shade_paragraph(p, fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    p._p.get_or_add_pPr().append(shd)


def _shade_cell(cell, fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    cell._tc.get_or_add_tcPr().append(shd)


def _rtl(p):
    p.alignment = WD_ALIGN_PARAGRAPH.RIGHT
    p._p.get_or_add_pPr().append(OxmlElement("w:bidi"))
    for r in p.runs:
        r._r.get_or_add_rPr().append(OxmlElement("w:rtl"))


def _page_border(section):
    sect = section._sectPr
    borders = OxmlElement("w:pgBorders")
    borders.set(qn("w:offsetFrom"), "page")
    for side in ("top", "left", "bottom", "right"):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:val"), "single")
        el.set(qn("w:sz"), "12")
        el.set(qn("w:space"), "24")
        el.set(qn("w:color"), "000000")
        borders.append(el)
    sect.find(qn("w:pgMar")).addnext(borders)                # the position Word expects


def _page_number(section):
    p = section.footer.paragraphs[0]
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = p.add_run()
    for kind in ("begin", "instr", "end"):
        if kind == "instr":
            el = OxmlElement("w:instrText")
            el.set(qn("xml:space"), "preserve")
            el.text = "PAGE"
        else:
            el = OxmlElement("w:fldChar")
            el.set(qn("w:fldCharType"), kind)
        run._r.append(el)
    run.font.size = Pt(11)
    run.font.name = FONT


_INLINE = re.compile(r"(\*\*.+?\*\*|`.+?`|\*[^*\s][^*]*?\*)")


def _inline(p, text: str, size: float | None = None):
    """**bold**, *italic* and `code` inside a line."""
    for part in _INLINE.split(text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**") and len(part) > 4:
            r = p.add_run(part[2:-2])
            r.bold = True
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            r = p.add_run(part[1:-1])
            r.font.name = "Consolas"
            _fonts(r._r.get_or_add_rPr(), "Consolas")
        elif part.startswith("*") and part.endswith("*") and len(part) > 2:
            r = p.add_run(part[1:-1])
            r.italic = True
        else:
            r = p.add_run(part)
        if size:
            r.font.size = Pt(size)


# ------------------------------------------------------------------ markdown -> blocks
class IncrementalMarkdown:
    """Turns Markdown into blocks while it is still being written: feed() gives the blocks that just became complete."""

    def __init__(self):
        self.buf = ""
        self.para: list[str] = []
        self.code: list[str] | None = None
        self.table: list[list[str]] = []

    def _flush_para(self, out):
        if self.para:
            out.append({"type": "p", "text": " ".join(x.strip() for x in self.para)})
            self.para.clear()

    def _flush_table(self, out):
        if self.table:
            out.append({"type": "table", "rows": self.table})
            self.table = []

    def _line(self, line: str) -> list[dict]:
        out: list[dict] = []
        s = line.strip()
        if self.code is not None:
            if s.startswith("```"):
                out.append({"type": "code", "lines": self.code})
                self.code = None
            else:
                self.code.append(line.rstrip())
            return out
        is_table = s.startswith("|") and s.count("|") >= 2
        if self.table and not is_table:
            self._flush_table(out)
        if s.startswith("```"):
            self._flush_para(out)
            self.code = []
        elif is_table:
            self._flush_para(out)
            cells = [c.strip() for c in s.strip("|").split("|")]
            if not all(re.fullmatch(r":?-{2,}:?", c) for c in cells):
                self.table.append(cells)
        elif re.match(r"^#{1,3}\s+\S", s):
            self._flush_para(out)
            level = len(s) - len(s.lstrip("#"))
            out.append({"type": "h", "level": level, "text": s[level:].strip()})
        elif re.match(r"^[-*\u2022]\s+\S", s):
            self._flush_para(out)
            out.append({"type": "bullet", "text": re.sub(r"^[-*\u2022]\s+", "", s)})
        elif re.match(r"^\d+[.)]\s+\S", s):
            self._flush_para(out)
            m = re.match(r"^(\d+)[.)]\s+(.*)$", s)
            out.append({"type": "number", "n": int(m.group(1)), "text": m.group(2)})
        elif re.fullmatch(r"[-_*]{3,}", s) or not s:
            self._flush_para(out)
        else:
            self.para.append(s)
        return out

    def feed(self, text: str) -> list[dict]:
        self.buf += text
        out: list[dict] = []
        while "\n" in self.buf:
            line, self.buf = self.buf.split("\n", 1)
            out += self._line(line)
        return out

    def finish(self) -> list[dict]:
        out = self._line(self.buf) if self.buf.strip() else []
        self.buf = ""
        self._flush_para(out)
        self._flush_table(out)
        if self.code is not None:
            out.append({"type": "code", "lines": self.code})
            self.code = None
        return out


def parse_markdown(md: str) -> list[dict]:
    parser = IncrementalMarkdown()
    return parser.feed(md.replace("\r", "") + "\n") + parser.finish()


def split_title(md: str) -> tuple[str, str]:
    """('Title', rest of the text) - the first '# ' line is the title."""
    lines = md.strip().split("\n")
    for idx, line in enumerate(lines):
        if re.match(r"^#\s+\S", line.strip()):
            return line.strip()[1:].strip(), "\n".join(lines[idx + 1:]).strip()
        if line.strip():
            break
    return "", md.strip()


# ------------------------------------------------------------------ the document
def build(markdown: str, info: dict, lang: str | None, path: Path, with_body: bool = True) -> Path:
    rtl = L.is_rtl(lang)
    east = EAST_ASIAN.get(lang or "")
    title, body_md = split_title(markdown)
    title = title or info.get("title") or "Assignment"

    doc = Document()
    sec = doc.sections[0]
    sec.page_width, sec.page_height = Mm(210), Mm(297)
    sec.left_margin = sec.right_margin = sec.top_margin = sec.bottom_margin = Mm(25.4)
    _page_border(sec)
    _page_number(sec)

    normal = doc.styles["Normal"]
    _style_font(normal, FONT, 12, east_asia=east)
    if lang in COMPLEX:                                   # Urdu / Arabic text uses its own font and size
        cs_font, cs_size = COMPLEX[lang]
        rpr = normal.element.get_or_add_rPr()
        rpr.find(qn("w:rFonts")).set(qn("w:cs"), cs_font)
        _cs(rpr, cs_size)
    pf = normal.paragraph_format
    pf.space_after, pf.space_before = Pt(6), Pt(0)
    pf.line_spacing_rule, pf.line_spacing = WD_LINE_SPACING.MULTIPLE, 1.5
    pf.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    for name, size, italic in (("Heading 1", 14, False), ("Heading 2", 13, False), ("Heading 3", 12, True)):
        st = doc.styles[name]
        _style_font(st, FONT, size, bold=True, italic=italic, color=RGBColor(0, 0, 0), east_asia=east)
        st.paragraph_format.space_before, st.paragraph_format.space_after = Pt(12), Pt(6)
        st.paragraph_format.keep_with_next = True
        st.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT

    # ---- title and student information ----
    tp = doc.add_paragraph()
    tp.alignment = WD_ALIGN_PARAGRAPH.CENTER
    tp.paragraph_format.space_after = Pt(14)
    r = tp.add_run(title)
    r.bold, r.font.size = True, Pt(20)
    _cs(r._r.get_or_add_rPr(), 20, True)
    if rtl:
        _rtl(tp)
        tp.alignment = WD_ALIGN_PARAGRAPH.CENTER

    rows = [
        ("Student Name", info.get("student") or BLANK), ("Roll No", info.get("roll") or BLANK),
        ("Teacher", info.get("teacher") or BLANK), ("University", info.get("university") or BLANK),
        ("Course", info.get("course") or BLANK), ("Date", info.get("date") or date.today().strftime("%d %B %Y")),
    ]
    table = doc.add_table(rows=len(rows), cols=2)
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    for row, (label, value) in zip(table.rows, rows):
        row.cells[0].width, row.cells[1].width = Mm(45), Mm(115)
        _shade_cell(row.cells[0], "E7E6E6")
        for cell, text, bold in ((row.cells[0], label, True), (row.cells[1], value, False)):
            p = cell.paragraphs[0]
            p.alignment = WD_ALIGN_PARAGRAPH.LEFT
            p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(2), 1.15
            run = p.add_run(text)
            run.bold, run.font.size = bold, Pt(11)
    doc.add_paragraph().paragraph_format.space_after = Pt(6)

    if with_body:
        _write_blocks(doc, parse_markdown(body_md), rtl)
    doc.save(str(path))
    return path


def _write_blocks(doc, blocks: list[dict], rtl: bool):
    for b in blocks:
        t = b["type"]
        if t == "h":
            # '##' = main heading (Heading 1), '###' = sub heading (Heading 2); the title '#' is written at the top
            p = doc.add_heading(b["text"], level={1: 1, 2: 1, 3: 2}[b["level"]])
        elif t == "p":
            p = doc.add_paragraph()
            _inline(p, b["text"])
        elif t == "bullet":
            p = doc.add_paragraph(style="List Bullet")
            _inline(p, b["text"])
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        elif t == "number":
            p = doc.add_paragraph(style="List Number")
            _inline(p, b["text"])
            p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
        elif t == "code":
            for line in b["lines"] or [""]:
                p = doc.add_paragraph()
                run = p.add_run(line if line else " ")
                run.font.name, run.font.size = "Consolas", Pt(10)
                _fonts(run._r.get_or_add_rPr(), "Consolas")
                p.paragraph_format.line_spacing, p.paragraph_format.space_after = 1.0, Pt(0)
                p.paragraph_format.left_indent = Mm(6)
                p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.LEFT
                _shade_paragraph(p, "F2F2F2")
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue
        elif t == "table":
            rows = b["rows"]
            if not rows:
                continue
            cols = max(len(r) for r in rows)
            table = doc.add_table(rows=len(rows), cols=cols)
            table.style = "Table Grid"
            table.alignment = WD_TABLE_ALIGNMENT.CENTER
            for ri, row in enumerate(rows):
                for ci in range(cols):
                    cell = table.rows[ri].cells[ci]
                    p = cell.paragraphs[0]
                    p.alignment = WD_ALIGN_PARAGRAPH.LEFT
                    p.paragraph_format.space_after, p.paragraph_format.line_spacing = Pt(2), 1.15
                    _inline(p, row[ci] if ci < len(row) else "", size=11)
                    if ri == 0:
                        for r in p.runs:
                            r.bold = True
                        _shade_cell(cell, "D9E2F3")
            doc.add_paragraph().paragraph_format.space_after = Pt(4)
            continue
        else:
            continue
        if rtl:
            _rtl(p)
