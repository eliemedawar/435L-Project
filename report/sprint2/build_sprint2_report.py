"""Assemble the Sprint II Word report from each member's sections. Developed by: Elie Medawar.

    python report/sprint2/build_sprint2_report.py          -> report/sprint2/Sprint2_Report.docx

Each member writes report/sprint2/<firstname>/SECTIONS.md with chapters numbered as in the brief:

    ## 3. Sprint II Overview
    ## 4. PyBuilder and Makefile
    ## 5. Pytest ...
    ## 6. Docker ...
    ## 7. Profiling ...
    ## 8. HTTP Status Codes and Error Handling
    ## 9. Professional Enhancement 1 – <name> (<owner>)
    ## 10. Professional Enhancement 2 – <name> (<owner>)
    ## 11. Professional Enhancement 3 – <name> (<owner>)
    ## 12. Limitations and Lessons Learned
    ## 13. References

and puts images in report/sprint2/<firstname>/img/. Inside a chapter, `### Service` sub-headings and
`[[img:NAME]]` tags are allowed; img_manifest.json (if present) gives each image its caption. A member whose
file or chapter is missing gets a visible "to be added" placeholder, so gaps are obvious before submission.
"""
import importlib.util
import json
import re
import tempfile
import time
from pathlib import Path

from docx import Document
from PIL import Image
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
spec = importlib.util.spec_from_file_location("sprint1_builder", ROOT / "report" / "build_final_report.py")
helpers = importlib.util.module_from_spec(spec)
spec.loader.exec_module(helpers)          # reuse the Sprint I Markdown/picture/TOC helpers (no Sprint I file changes)

MEMBERS = [("Elie Medawar", "elie"), ("Marc Bteich", "marc"), ("Zoulfikar Shokor", "zoulfikar")]
CHAPTERS = {3: "Sprint II Overview", 4: "PyBuilder and Makefile", 5: "Pytest: Strategy, Test Cases and Execution",
            6: "Docker: Images, Containers, Networking and Compose", 7: "CPU, Line, Memory and Coverage Profiling",
            8: "HTTP Status Codes and Error Handling", 9: "Professional Enhancement 1",
            10: "Professional Enhancement 2", 11: "Professional Enhancement 3",
            12: "Limitations and Lessons Learned", 13: "References"}
REPO = "https://github.com/eliemedawar/435L-Project"


def member_chapters(folder):
    source = HERE / folder / "SECTIONS.md"
    if not source.exists():
        return {}
    chapters, current = {}, None
    for line in source.read_text(encoding="utf-8").splitlines():
        match = re.match(r"^## (\d+)\.\s*(.*)$", line)
        if match:
            current = int(match.group(1))
            chapters[current] = {"title": match.group(2).strip(), "lines": []}
        elif current is not None:
            chapters[current]["lines"].append(line)
    return chapters


COMPACT_DIR = Path(tempfile.gettempdir()) / "sidrms_sprint2_report_img"
MAX_WIDTH = 1600          # pixels; the page shows images 6.3 inches wide, so this is still about 250 dpi
MAX_SLICES = 3           # a very tall capture is shown as at most three page-sized slices


def compact(png, folder):
    """A smaller copy of a screenshot for the Word file: at most MAX_WIDTH wide and reduced to a 256-colour
    palette (screenshots of terminals and pages have few colours). The original evidence image is not changed."""
    with Image.open(png) as image:
        if image.height > image.width * 1.25 * MAX_SLICES:
            return png        # shortened in the report with a note that names the full capture's repository path
    target = COMPACT_DIR / folder / png.name
    if target.exists() and target.stat().st_mtime >= png.stat().st_mtime:
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    with Image.open(png) as image:
        image = image.convert("RGB")
        if image.width > MAX_WIDTH:
            image = image.resize((MAX_WIDTH, round(image.height * MAX_WIDTH / image.width)), Image.LANCZOS)
        image.quantize(colors=256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(target, optimize=True)
    return target if target.stat().st_size < png.stat().st_size else png


def image_handler(folder):
    manifest_file = HERE / folder / "img_manifest.json"
    captions = {}
    if manifest_file.exists():
        captions = {s["name"]: s["caption"] for s in json.loads(manifest_file.read_text(encoding="utf-8"))}

    def handler(document, tag):
        if not tag.startswith("img:"):
            return
        name = tag[4:]
        png = HERE / folder / "img" / f"{name}.png"
        if png.exists():
            helpers.add_picture(document, compact(png, folder), captions.get(name, name), width_in=6.3, max_slices=MAX_SLICES)
        else:
            missing = document.add_paragraph()
            run = missing.add_run(f"[Missing image: {folder}/img/{name}.png]")
            run.bold, run.italic = True, True
    return handler


def placeholder(document, name):
    paragraph = document.add_paragraph()
    run = paragraph.add_run(f"({name}'s part of this section is to be added.)")
    run.italic, run.bold = True, True


def main():
    document = Document()
    document.styles["Normal"].font.name = "Calibri"
    document.styles["Normal"].font.size = Pt(11)

    # 1. Title page
    for _ in range(5):
        document.add_paragraph()
    for text, size, bold in (("Security Incident Detection and Response Management System", 24, True),
                             ("Final Project – Sprint II: Professional Engineering Enhancements", 16, False),
                             ("Software Tools Lab (430L) – Fall 2026–2027", 13, False)):
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = p.add_run(text)
        run.font.size, run.bold = Pt(size), bold
    document.add_paragraph()
    for text in ("Students: " + ", ".join(name for name, _ in MEMBERS), f"Date of submission: {time.strftime('%d %B %Y').lstrip('0')}",
                 f"GitHub repository: {REPO}"):
        p = document.add_paragraph()
        p.alignment = WD_ALIGN_PARAGRAPH.CENTER
        p.add_run(text).font.size = Pt(12)
    helpers.page_break(document)

    # 2. Table of contents (automatically generated by Word)
    document.add_heading("2. Table of Contents", level=1)
    helpers.add_toc(document)
    helpers.page_break(document)

    sources = [(name, folder, member_chapters(folder), image_handler(folder)) for name, folder in MEMBERS]
    for number, title in CHAPTERS.items():
        document.add_heading(f"{number}. {title}", level=1)
        for index, (name, folder, chapters, handler) in enumerate(sources, 1):
            chapter = chapters.get(number)
            subtitle = chapter["title"] if chapter and number in (9, 10, 11) else title
            if number in (9, 10, 11) and chapter:
                subtitle = re.sub(r"^Professional Enhancement \d+\s*[–-]\s*", "", subtitle)
            document.add_heading(f"{number}.{index} {subtitle} ({name})" if "(" not in subtitle
                                 else f"{number}.{index} {subtitle}", level=2)
            if chapter:
                helpers.add_markdown(document, "\n".join(chapter["lines"]), HERE / folder, heading_offset=1,
                                     shot_handler=handler)
            else:
                placeholder(document, name)

    out = HERE / "Sprint2_Report.docx"
    document.save(out)
    print(f"Saved {out.relative_to(ROOT)} ({out.stat().st_size / 1e6:.1f} MB); members with sections: "
          + ", ".join(name for name, _, chapters, _ in sources if chapters))


if __name__ == "__main__":
    main()
