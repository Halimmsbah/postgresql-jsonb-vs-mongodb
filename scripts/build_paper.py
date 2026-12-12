"""Assemble the full paper draft from docs/paper/sections/*.md and build a review DOCX.

Usage (from the repository root):
    python3 scripts/build_paper.py                 # writes docs/paper/paper_full_draft.md + word counts
    <venv-with-python-docx>/bin/python scripts/build_paper.py --docx   # also writes paper_full_draft.docx

No IEEE formatting is applied: the DOCX is a plain review build (headings, paragraphs, lists, tables, figures).
"""
from __future__ import annotations

import re
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEC = ROOT / "docs" / "paper" / "sections"
OUT_MD = ROOT / "docs" / "paper" / "paper_full_draft.md"
OUT_DOCX = ROOT / "docs" / "paper" / "paper_full_draft.docx"

TITLE = ("PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of "
         "Document Size, Nesting Depth and Indexing Strategy")  # DECISIONS D-51
AUTHOR = "[Author details to be added]"
BODY = ["01_introduction.md", "02_background_related_work.md", "03_research_methodology.md",
        "04_experimental_results.md", "05_discussion.md", "06_limitations_and_threats.md",
        "07_conclusion_and_future_work.md", "07b_data_and_code_availability.md"]


def strip_comments(t: str) -> str:
    return re.sub(r"<!--.*?-->\n*", "", t, flags=re.S)


def assemble() -> tuple[str, dict]:
    parts = [f"# {TITLE}\n\n{AUTHOR}\n"]
    abstract = strip_comments((SEC / "00_abstract.md").read_text()).strip()
    parts.append(abstract + "\n")
    refs = ""
    for name in BODY:
        t = strip_comments((SEC / name).read_text())
        if name.startswith("02_"):
            i = t.index("## References")
            refs = t[i:].replace("## References", "# REFERENCES", 1)
            t = t[:i]
        # figure paths are relative to sections/; the combined file lives one level up
        t = t.replace("](../../../results/", "](../../results/")
        parts.append(t.strip() + "\n")
    parts.append(refs.strip() + "\n")
    parts.append(strip_comments((SEC / "08_appendix_supplementary_tables.md").read_text()).strip() + "\n")
    md = "\n\n".join(parts)

    def words(t: str) -> int:
        t = re.sub(r"!\[[^\]]*\]\([^)]*\)", lambda m: m.group(0).split("](")[0][2:], t)  # keep captions
        t = re.sub(r"[#*`|]|^-+$|^\|?-[-|]+$", " ", t, flags=re.M)
        return len(t.split())

    tables = sum(words(l) for l in md.splitlines() if l.startswith("|"))
    main = md[: md.index("# REFERENCES")]
    counts = {
        "total": words(md),
        "abstract": words(abstract.split("**Index Terms**")[0].replace("# Abstract", "")),
        "main_text_incl_tables_and_captions": words(main) - words(abstract) - words(parts[0]),
        "tables_in_main_text": sum(words(l) for l in main.splitlines() if l.startswith("|")),
        "references": words(refs),
        "appendix": words(parts[-1]),
        "all_table_rows": tables,
    }
    return md, counts


# ---------------------------------------------------------------- DOCX (review build only)
INLINE = re.compile(r"(\*\*[^*]+\*\*|\*[^*]+\*|`[^`]+`)")


def add_inline(par, text: str) -> None:
    for tok in INLINE.split(text):
        if not tok:
            continue
        if tok.startswith("**") and tok.endswith("**"):
            par.add_run(tok[2:-2]).bold = True
        elif tok.startswith("`") and tok.endswith("`"):
            r = par.add_run(tok[1:-1]); r.font.name = "Consolas"
        elif tok.startswith("*") and tok.endswith("*") and len(tok) > 2:
            par.add_run(tok[1:-1]).italic = True
        else:
            par.add_run(tok)


def build_docx(md: str) -> None:
    from docx import Document
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.shared import Inches, Pt

    doc = Document()
    doc.core_properties.title = TITLE
    doc.styles["Normal"].font.name = "Times New Roman"
    doc.styles["Normal"].font.size = Pt(11)
    lines = md.splitlines()
    i = 0
    first_h1 = True
    while i < len(lines):
        line = lines[i]
        if not line.strip():
            i += 1; continue
        if line.startswith("|"):
            block = []
            while i < len(lines) and lines[i].startswith("|"):
                block.append(lines[i]); i += 1
            rows = [[c.strip() for c in r.strip().strip("|").split("|")] for r in block
                    if not re.match(r"^\|[\s\-|:]+\|?$", r)]
            ncol = max(len(r) for r in rows)
            tbl = doc.add_table(rows=len(rows), cols=ncol)
            tbl.style = "Table Grid"
            for r, row in enumerate(rows):
                for c in range(ncol):
                    cell = tbl.cell(r, c); cell.text = ""
                    p = cell.paragraphs[0]
                    add_inline(p, row[c] if c < len(row) else "")
                    for run in p.runs:
                        run.font.size = Pt(8); run.bold = run.bold or r == 0
            continue
        m = re.match(r"^!\[(.*)\]\((.*)\)$", line.strip())
        if m:
            img = (OUT_MD.parent / m.group(2)).resolve()
            if img.exists():
                doc.add_picture(str(img), width=Inches(6.3))
                doc.paragraphs[-1].alignment = WD_ALIGN_PARAGRAPH.CENTER
            cap = doc.add_paragraph(); add_inline(cap, m.group(1))
            for run in cap.runs:
                run.font.size = Pt(9)
            i += 1; continue
        h = re.match(r"^(#{1,3}) (.*)$", line)
        if h:
            level, text = len(h.group(1)), h.group(2)
            if first_h1:
                t = doc.add_heading(text, level=0); first_h1 = False
            else:
                doc.add_heading(text, level=level)
            i += 1; continue
        if re.match(r"^\s*[-*] ", line):
            p = doc.add_paragraph(style="List Bullet"); add_inline(p, re.sub(r"^\s*[-*] ", "", line))
            i += 1; continue
        if re.match(r"^\d+\. ", line):
            p = doc.add_paragraph(style="List Number"); add_inline(p, re.sub(r"^\d+\. ", "", line))
            i += 1; continue
        p = doc.add_paragraph()
        add_inline(p, line)
        if line.startswith("TABLE "):
            p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        i += 1
    doc.save(OUT_DOCX)


if __name__ == "__main__":
    md, counts = assemble()
    OUT_MD.write_text(md)
    for k, v in counts.items():
        print(f"{k}: {v:,}")
    if "--docx" in sys.argv:
        build_docx(md)
        print("wrote", OUT_DOCX.relative_to(ROOT))
