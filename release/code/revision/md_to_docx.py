"""Convert the WWW 2027 action plan (or any similar Markdown) to .docx.

No pandoc on this host, so this is a focused converter for the constructs the
plan actually uses: ATX headings, pipe tables, task-list checkboxes, bullets,
ordered lists, blockquotes, horizontal rules, and inline bold / italic / code /
links.

Two deliberate choices for Word:
  * the ✅/🟡/❌ status markers become COLOURED BOLD TEXT (green / amber / red).
    Emoji render inconsistently across Word versions and platforms; a coloured
    label does not, and the words DONE / PARTLY DONE / NOT DONE carry the
    meaning on their own.
  * `- [x]` / `- [ ]` become ☑ / ☐ in a symbol-safe font, kept hanging-indented
    so a long sub-item with a trailing note stays readable.

Usage:
    python3 wwwreviews/code/md_to_docx.py INPUT.md [OUTPUT.docx]
"""
from __future__ import annotations

import os
import re
import sys

from docx import Document
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

GREEN = RGBColor(0x1B, 0x7F, 0x3B)
AMBER = RGBColor(0xA8, 0x6A, 0x00)
RED = RGBColor(0xB3, 0x1D, 0x28)
GREY = RGBColor(0x55, 0x55, 0x55)
CODE_BG = "F2F2F2"

STATUS = [("✅", "DONE", GREEN), ("🟡", "PARTLY DONE", AMBER), ("❌", "NOT DONE", RED)]

# ---------------------------------------------------------------- inline

TOKEN = re.compile(
    r"(\*\*\*.+?\*\*\*|\*\*.+?\*\*|(?<!\*)\*(?!\s)[^*]+?(?<!\s)\*(?!\*)|`[^`]+`"
    r"|\[[^\]]+\]\([^)]+\))")


def add_inline(par, text, base_bold=False, base_italic=False, color=None, size=None):
    """Render inline markdown into `par`, recursively. Returns the paragraph."""
    parts = TOKEN.split(text)
    if len(parts) == 1:                      # base case: nothing left to parse
        if parts[0]:
            run = par.add_run(parts[0])
            run.bold, run.italic = base_bold, base_italic
            if size:
                run.font.size = size
            if color is not None:
                run.font.color.rgb = color
        return par
    for part in parts:
        if not part:
            continue
        bold, italic, code = base_bold, base_italic, False
        body = part
        if part.startswith("***") and part.endswith("***") and len(part) > 6:
            add_inline(par, part[3:-3], True, True, color, size)
            continue
        elif part.startswith("**") and part.endswith("**") and len(part) > 4:
            # recurse: a bold span can contain `code`, which a single pass would
            # emit with its backticks intact
            add_inline(par, part[2:-2], True, base_italic, color, size)
            continue
        elif (part.startswith("*") and part.endswith("*") and len(part) > 2
              and not part.startswith("**")):
            add_inline(par, part[1:-1], base_bold, True, color, size)
            continue
        elif part.startswith("`") and part.endswith("`") and len(part) > 2:
            body, code = part[1:-1], True
        else:
            m = re.fullmatch(r"\[([^\]]+)\]\(([^)]+)\)", part)
            if m:
                body = m.group(1)
                run = par.add_run(body)
                run.bold, run.italic = bold, italic
                run.font.color.rgb = RGBColor(0x1F, 0x4E, 0x79)
                run.underline = True
                if size:
                    run.font.size = size
                continue
        run = par.add_run(body)
        run.bold, run.italic = bold, italic
        if code:
            run.font.name = "Consolas"
            run.font.size = Pt(9) if not size else size
            shd = OxmlElement("w:shd")
            shd.set(qn("w:fill"), CODE_BG)
            run._element.get_or_add_rPr().append(shd)
        else:
            if size:
                run.font.size = size
            if color is not None:
                run.font.color.rgb = color
    return par


def add_status_heading(doc, text, level):
    """A task heading like '### E09 ... — ✅ **DONE**' with a coloured label."""
    for emoji, label, colour in STATUS:
        if emoji in text:
            head, _, tail = text.partition(emoji)
            p = doc.add_heading(level=level)
            add_inline(p, head.rstrip().rstrip("—").rstrip())
            p.add_run("  ")
            # tail is like ' **DONE** (blocked on annotators; package built)'
            m = re.match(r"\s*\*\*(.+?)\*\*(.*)", tail)
            lab, rest = (m.group(1), m.group(2)) if m else (label, tail)
            r = p.add_run(f"[{lab}]")
            r.bold = True
            r.font.color.rgb = colour
            if rest.strip():
                add_inline(p, " " + rest.strip(), color=GREY)
            return True
    return False


# ----------------------------------------------------------------- blocks

def add_table(doc, rows):
    header, body = rows[0], rows[2:]          # rows[1] is the |---| separator
    t = doc.add_table(rows=1, cols=len(header))
    t.style = "Light Grid Accent 1"
    t.alignment = WD_TABLE_ALIGNMENT.LEFT
    t.autofit = True
    for i, cell in enumerate(header):
        p = t.rows[0].cells[i].paragraphs[0]
        add_inline(p, cell.strip(), base_bold=True, size=Pt(9))
    for row in body:
        cells = t.add_row().cells
        for i, cell in enumerate(row[:len(header)]):
            p = cells[i].paragraphs[0]
            add_inline(p, cell.strip(), size=Pt(9))
    doc.add_paragraph()
    return t


def add_hrule(doc):
    p = doc.add_paragraph()
    pPr = p._p.get_or_add_pPr()
    bdr = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    for k, v in (("w:val", "single"), ("w:sz", "6"), ("w:space", "1"),
                 ("w:color", "BBBBBB")):
        bottom.set(qn(k), v)
    bdr.append(bottom)
    pPr.append(bdr)


def split_row(line):
    line = line.strip()
    if line.startswith("|"):
        line = line[1:]
    if line.endswith("|"):
        line = line[:-1]
    return line.split("|")


def convert(md_path, docx_path):
    lines = open(md_path, encoding="utf-8").read().split("\n")
    doc = Document()

    st = doc.styles["Normal"]
    st.font.name = "Calibri"
    st.font.size = Pt(10.5)
    st.paragraph_format.space_after = Pt(6)
    for name, size in (("Heading 1", 18), ("Heading 2", 14), ("Heading 3", 11.5)):
        s = doc.styles[name]
        s.font.name = "Calibri"
        s.font.size = Pt(size)
        s.font.color.rgb = RGBColor(0x1F, 0x3B, 0x57)
        s.paragraph_format.space_before = Pt(14 if name != "Heading 3" else 10)
        s.paragraph_format.space_after = Pt(4)
    for sec in doc.sections:
        sec.left_margin = sec.right_margin = Inches(0.8)
        sec.top_margin = sec.bottom_margin = Inches(0.7)

    i, n = 0, len(lines)
    counts = {"heading": 0, "table": 0, "checkbox": 0, "bullet": 0, "para": 0}

    while i < n:
        line = lines[i]
        stripped = line.strip()

        if not stripped:
            i += 1
            continue

        if stripped.startswith("---") and set(stripped) <= {"-"}:
            add_hrule(doc)
            i += 1
            continue

        m = re.match(r"^(#{1,6}) +(.*)$", line)
        if m:
            level, text = len(m.group(1)), m.group(2)
            counts["heading"] += 1
            if not add_status_heading(doc, text, min(level, 4)):
                p = doc.add_heading(level=min(level, 4))
                add_inline(p, text)
            i += 1
            continue

        if stripped.startswith("|") and i + 1 < n and re.match(r"^\|[\s:\-|]+\|?\s*$",
                                                               lines[i + 1].strip()):
            block = []
            while i < n and lines[i].strip().startswith("|"):
                block.append(split_row(lines[i]))
                i += 1
            add_table(doc, block)
            counts["table"] += 1
            continue

        m = re.match(r"^- \[([ xX])\] +(.*)$", line)
        if m:
            done = m.group(1).lower() == "x"
            p = doc.add_paragraph()
            pf = p.paragraph_format
            pf.left_indent = Inches(0.33)
            pf.first_line_indent = Inches(-0.25)
            pf.space_after = Pt(4)
            box = p.add_run("\u2611  " if done else "\u2610  ")
            box.font.name = "Segoe UI Symbol"
            box.bold = True
            box.font.color.rgb = GREEN if done else RED
            add_inline(p, m.group(2), size=Pt(10))
            counts["checkbox"] += 1
            i += 1
            continue

        m = re.match(r"^> ?(.*)$", line)
        if m:
            buf = []
            while i < n and re.match(r"^> ?", lines[i]):
                buf.append(re.sub(r"^> ?", "", lines[i]))
                i += 1
            p = doc.add_paragraph()
            p.paragraph_format.left_indent = Inches(0.3)
            add_inline(p, " ".join(x.strip() for x in buf if x.strip()),
                       color=GREY, size=Pt(9.5))
            pPr = p._p.get_or_add_pPr()
            bdr = OxmlElement("w:pBdr")
            left = OxmlElement("w:left")
            for k, v in (("w:val", "single"), ("w:sz", "18"), ("w:space", "8"),
                         ("w:color", "C8C8C8")):
                left.set(qn(k), v)
            bdr.append(left)
            pPr.append(bdr)
            continue

        m = re.match(r"^(\d+)\. +(.*)$", line)
        if m:
            p = doc.add_paragraph(style="List Number")
            add_inline(p, m.group(2))
            counts["bullet"] += 1
            i += 1
            continue

        m = re.match(r"^- +(.*)$", line)
        if m:
            p = doc.add_paragraph(style="List Bullet")
            add_inline(p, m.group(1))
            counts["bullet"] += 1
            i += 1
            continue

        # Soft-wrapped prose: consecutive plain lines are one paragraph, or a
        # bold span broken across a line break never closes. Lines beginning
        # with "**" are kept separate -- in this document they are labelled
        # blocks (**Result:**, **Artifacts:**) that read better apart.
        buf = [stripped]
        j = i + 1
        while j < n:
            nxt = lines[j].strip()
            if (not nxt or nxt.startswith(("#", "|", "- ", "> ", "**", "---"))
                    or re.match(r"^\d+\. ", nxt)):
                break
            buf.append(nxt)
            j += 1
        p = doc.add_paragraph()
        add_inline(p, " ".join(buf))
        counts["para"] += 1
        i = j

    doc.save(docx_path)
    return counts


if __name__ == "__main__":
    src = sys.argv[1]
    dst = sys.argv[2] if len(sys.argv) > 2 else os.path.splitext(src)[0] + ".docx"
    c = convert(src, dst)
    print(f"{src}\n  -> {dst}  ({os.path.getsize(dst):,} bytes)")
    print("  " + ", ".join(f"{v} {k}" for k, v in c.items()))
