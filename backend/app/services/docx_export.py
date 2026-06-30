"""Render generated problems to a Word .docx: a worksheet plus a separate answer key.

Word handles Cyrillic natively, so there is no font registration to worry about.
"""
import io

from docx import Document
from docx.shared import Pt
from docx.enum.text import WD_ALIGN_PARAGRAPH

from ..models import GeneratedProblem, CategorySet


def _add_multiline(paragraph, text: str) -> None:
    """Add text to a paragraph preserving newlines as soft line breaks."""
    lines = (text or "").split("\n")
    for i, line in enumerate(lines):
        if i > 0:
            paragraph.add_run().add_break()
        if line:
            paragraph.add_run(line)


def build_docx(
    problems: list[GeneratedProblem],
    *,
    title: str,
    category_set: CategorySet | None = None,
    include_answer_key: bool = True,
) -> bytes:
    cat_names = {c.id: c.name for c in (category_set.categories if category_set else [])}

    doc = Document()
    # Base font that reliably renders Bulgarian.
    normal = doc.styles["Normal"]
    normal.font.name = "Calibri"
    normal.font.size = Pt(12)

    heading = doc.add_paragraph()
    heading.alignment = WD_ALIGN_PARAGRAPH.CENTER
    run = heading.add_run(title)
    run.bold = True
    run.font.size = Pt(18)

    for i, p in enumerate(problems, 1):
        para = doc.add_paragraph()
        para.paragraph_format.space_after = Pt(10)
        para.add_run(f"{i}. ").bold = True
        _add_multiline(para, p.text)

    if include_answer_key and problems:
        doc.add_page_break()
        ans_title = doc.add_paragraph()
        ans_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        run = ans_title.add_run("Отговори")
        run.bold = True
        run.font.size = Pt(18)

        for i, p in enumerate(problems, 1):
            para = doc.add_paragraph()
            para.paragraph_format.space_after = Pt(4)
            para.add_run(f"{i}. ").bold = True
            _add_multiline(para, p.answer or "—")
            cat = cat_names.get(p.category_id, p.category_id or "")
            if cat:
                run = para.add_run(f"  ({cat})")
                run.italic = True
                run.font.size = Pt(10)

    buf = io.BytesIO()
    doc.save(buf)
    return buf.getvalue()
