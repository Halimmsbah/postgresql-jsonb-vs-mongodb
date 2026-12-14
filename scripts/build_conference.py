"""Assemble the conference cut from docs/paper/conference/sections/*.md into docs/paper/paper_conference.md
and print word counts per section.

    python3 scripts/build_conference.py

Prose words exclude headings, figure captions, table lines, table titles ("TABLE ...") and table notes
("Notes: ..."); those are counted separately. No template formatting is applied.
"""
import re
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
SEC = ROOT / "docs/paper/conference/sections"
OUT = ROOT / "docs/paper/paper_conference.md"
TITLE = ("PostgreSQL JSONB versus MongoDB: An Experimental Evaluation of the Impact of "
         "Document Size, Nesting Depth and Indexing Strategy")  # DECISIONS D-51
ORDER = ["00_abstract.md", "01_introduction.md", "02_related_work.md", "03_methodology.md", "04_results.md",
         "05_discussion.md", "06_limitations.md", "07_conclusion.md", "07b_data_and_code_availability.md",
         "09_references.md", "08_appendix.md"]


def words(t):
    t = re.sub(r"[#*`|]", " ", t)
    return len(t.split())


def split_counts(t):
    prose = tables = captions = 0
    for line in t.splitlines():
        s = line.strip()
        if not s or s.startswith("<!--") or s.startswith("#") or re.fullmatch(r"\|?[-:| ]+\|?", s):
            continue
        if s.startswith("|"):
            tables += words(s)
        elif s.startswith("!["):
            captions += words(s.split("](")[0][2:])
        elif s.startswith("TABLE ") or s.startswith("Notes:"):
            captions += words(s)
        elif s.startswith("**Index Terms**"):
            continue
        else:
            prose += words(s)
    return prose, tables, captions


def main():
    parts, rows = [f"# {TITLE}\n\n[Author details to be added]\n"], []
    for name in ORDER:
        t = re.sub(r"<!--.*?-->\n*", "", (SEC / name).read_text(), flags=re.S).strip()
        if name == "09_references.md":
            t = t.replace("## References", "# REFERENCES", 1)
        t = t.replace("](../../figures/", "](figures/").replace("](../../../../results/", "](../../results/")
        parts.append(t + "\n")
        rows.append((name, *split_counts(t)))
    OUT.write_text("\n\n".join(parts))
    print(f"{'section':38s} {'prose':>6s} {'tables':>7s} {'captions+notes':>15s}")
    main_prose = 0
    for n, p, tb, c in rows:
        print(f"{n:38s} {p:6d} {tb:7d} {c:15d}")
        if n not in ("00_abstract.md", "09_references.md", "08_appendix.md"):
            main_prose += p
    print(f"main-text prose (I-VII + availability, excl. abstract, references, captions, tables, appendix): {main_prose}")
    print(f"wrote {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
