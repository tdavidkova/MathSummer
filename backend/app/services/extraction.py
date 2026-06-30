"""Extract individual math problems from the source files in data/.

Handles three kinds of input:
  * images (.jpg/.jpeg/.png)            -> Azure OpenAI vision
  * PDFs (.pdf)                          -> embedded text if present, else render
                                            each page to an image and use vision
  * Word documents (.docx)               -> python-docx text, then LLM splitting

Every file is reduced to a list of normalized problem statements (Bulgarian).
"""
import base64
import io
import re
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document

from ..config import get_settings
from ..llm import chat_json, text_content, image_content

IMAGE_EXTS = {".jpg", ".jpeg", ".png", ".webp"}
PDF_EXTS = {".pdf"}
DOCX_EXTS = {".docx"}

# A PDF page with at least this many characters of embedded text is treated as a
# real text page; otherwise we treat it as a scan and send it to vision.
TEXT_PAGE_MIN_CHARS = 80

_SPLIT_SYSTEM = (
    "Ти си помощник, който извлича отделни математически задачи от текст на "
    "учебни материали за 2. клас (на български език). Върни ги дословно, без да "
    "решаваш и без да променяш числата."
)

_VISION_SYSTEM = (
    "Ти разчиташ снимки/сканирани страници с математически задачи за начален "
    "курс (на български). Извлечи всяка отделна задача като ясен текст. Запази "
    "числата и условията точно. Игнорирай декоративни елементи, номера на "
    "страници и празни редове за писане."
)

_JSON_INSTRUCTION = (
    'Върни JSON обект с ключ "problems" - масив от низове, по една задача на '
    "елемент. Ако няма задачи, върни празен масив."
)


def _encode_image_bytes(data: bytes, mime: str = "image/jpeg") -> str:
    b64 = base64.b64encode(data).decode("ascii")
    return f"data:{mime};base64,{b64}"


def _vision_extract(data_url: str, hint: str = "") -> list[str]:
    messages = [
        {"role": "system", "content": _VISION_SYSTEM},
        {
            "role": "user",
            "content": [
                text_content(f"{hint}\n{_JSON_INSTRUCTION}".strip()),
                image_content(data_url),
            ],
        },
    ]
    result = chat_json(messages, temperature=0.0)
    return _clean_list(result.get("problems", []))


def _text_split(raw_text: str) -> list[str]:
    """Use the LLM to split a blob of extracted text into discrete problems."""
    raw_text = raw_text.strip()
    if not raw_text:
        return []
    messages = [
        {"role": "system", "content": _SPLIT_SYSTEM},
        {
            "role": "user",
            "content": (
                f"{_JSON_INSTRUCTION}\n\nТекст:\n\"\"\"\n{raw_text}\n\"\"\""
            ),
        },
    ]
    result = chat_json(messages, temperature=0.0)
    return _clean_list(result.get("problems", []))


def _clean_list(items) -> list[str]:
    out: list[str] = []
    if not isinstance(items, list):
        return out
    for it in items:
        if isinstance(it, str):
            s = re.sub(r"\s+", " ", it).strip()
            if len(s) >= 3:
                out.append(s)
    return out


# ---------- per-format handlers ----------

def extract_from_image(path: Path) -> list[str]:
    data = path.read_bytes()
    mime = "image/png" if path.suffix.lower() == ".png" else "image/jpeg"
    return _vision_extract(_encode_image_bytes(data, mime),
                           hint=f"Източник: {path.name}.")


def extract_from_pdf(path: Path) -> list[str]:
    problems: list[str] = []
    doc = fitz.open(path)
    try:
        for page in doc:
            text = page.get_text("text").strip()
            if len(text) >= TEXT_PAGE_MIN_CHARS:
                problems.extend(_text_split(text))
            else:
                # Scanned page: render at ~200 DPI and use vision.
                pix = page.get_pixmap(matrix=fitz.Matrix(200 / 72, 200 / 72))
                img_bytes = pix.tobytes("png")
                problems.extend(
                    _vision_extract(
                        _encode_image_bytes(img_bytes, "image/png"),
                        hint=f"Източник: {path.name}, страница {page.number + 1}.",
                    )
                )
    finally:
        doc.close()
    return problems


def extract_from_docx(path: Path) -> list[str]:
    doc = Document(str(path))
    parts: list[str] = []
    for para in doc.paragraphs:
        if para.text.strip():
            parts.append(para.text.strip())
    for table in doc.tables:
        for row in table.rows:
            cells = [c.text.strip() for c in row.cells if c.text.strip()]
            if cells:
                parts.append(" | ".join(cells))
    return _text_split("\n".join(parts))


def extract_file(path: Path) -> list[str]:
    ext = path.suffix.lower()
    if ext in IMAGE_EXTS:
        return extract_from_image(path)
    if ext in PDF_EXTS:
        return extract_from_pdf(path)
    if ext in DOCX_EXTS:
        return extract_from_docx(path)
    raise ValueError(f"Unsupported file type: {ext}")


def list_source_files() -> list[Path]:
    data_dir = get_settings().data_path
    if not data_dir.exists():
        return []
    supported = IMAGE_EXTS | PDF_EXTS | DOCX_EXTS
    return sorted(
        p for p in data_dir.iterdir()
        if p.is_file() and p.suffix.lower() in supported and not p.name.startswith("~$")
    )
