"""Turn one untrusted CV file into the text a human reviewer would see.

Text a person cannot see (white or tiny text, text placed off the page, 'hidden' Word runs) is dropped and counted, never scored.
Scanned CVs go through local OCR. Nothing in the file is executed and nothing leaves this machine.
"""
import shutil
import subprocess
import tempfile
from dataclasses import dataclass
from pathlib import Path

import fitz  # PyMuPDF
from docx import Document

MAX_BYTES = 5_000_000
MAX_PAGES = 10
MAX_OCR_PAGES = 3
MIN_TEXT_CHARS = 40  # fewer visible characters than this means a scanned (image-only) PDF
TINY_PT = 3.0
OCR_TIMEOUT_S = 60


class ParseError(Exception):
    """The file could not be read. The message never contains CV content."""


@dataclass(frozen=True)
class ParsedCV:
    text: str  # visible text only
    ocr: bool
    hidden_chars: int  # characters that were present but invisible to a human reader
    pages: int


def _is_white(color: int) -> bool:
    return all(((color >> shift) & 0xFF) >= 240 for shift in (16, 8, 0))


def _pdf_visible_and_hidden(doc) -> tuple[str, int]:
    visible: list[str] = []
    hidden = 0
    for page in list(doc)[:MAX_PAGES]:
        for block in page.get_text("dict")["blocks"]:
            for line in block.get("lines", []):
                shown = []
                for span in line["spans"]:
                    txt = span["text"]
                    off_page = not fitz.Rect(span["bbox"]).intersects(page.rect)
                    if span["size"] < TINY_PT or _is_white(span["color"]) or off_page:
                        hidden += len(txt.strip())
                    else:
                        shown.append(txt)
                if shown:
                    visible.append("".join(shown))
    return "\n".join(visible), hidden


def _ocr(doc) -> str:
    exe = shutil.which("tesseract")
    if not exe:
        raise ParseError("scanned CV but OCR (tesseract) is not installed")
    out: list[str] = []
    with tempfile.TemporaryDirectory() as tmp:
        for i, page in enumerate(list(doc)[:MAX_OCR_PAGES]):
            img = Path(tmp) / f"p{i}.png"
            page.get_pixmap(dpi=200).save(str(img))
            try:
                r = subprocess.run([exe, str(img), "stdout", "-l", "eng"], capture_output=True, text=True, timeout=OCR_TIMEOUT_S, check=True)
            except (subprocess.SubprocessError, OSError):
                raise ParseError("OCR failed")
            out.append(r.stdout)
    return "\n".join(out)


def _parse_pdf(path: Path) -> ParsedCV:
    try:
        doc = fitz.open(path)
    except Exception:
        raise ParseError("not a readable PDF")
    with doc:
        if doc.needs_pass:
            raise ParseError("PDF is password protected")
        text, hidden = _pdf_visible_and_hidden(doc)
        if len(text.strip()) >= MIN_TEXT_CHARS:
            return ParsedCV(text, False, hidden, len(doc))
        return ParsedCV(_ocr(doc), True, hidden, len(doc))


def _run_hidden(run) -> bool:
    f = run.font
    if f.hidden:
        return True
    if f.size is not None and f.size.pt < TINY_PT:
        return True
    try:
        rgb = f.color.rgb if f.color is not None and f.color.type is not None else None
    except Exception:
        rgb = None
    return rgb is not None and all(c >= 240 for c in rgb)


def _parse_docx(path: Path) -> ParsedCV:
    try:
        d = Document(str(path))
    except Exception:
        raise ParseError("not a readable DOCX")
    paras = list(d.paragraphs) + [p for t in d.tables for row in t.rows for cell in row.cells for p in cell.paragraphs]
    lines, hidden = [], 0
    for p in paras:
        shown = []
        for r in p.runs:
            if _run_hidden(r):
                hidden += len(r.text.strip())
            else:
                shown.append(r.text)
        if shown:
            lines.append("".join(shown))
    return ParsedCV("\n".join(lines), False, hidden, 1)


def parse_cv(path: Path) -> ParsedCV:
    if not path.is_file():
        raise ParseError("CV file not found")
    if path.stat().st_size > MAX_BYTES:
        raise ParseError("CV file is too large")
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        return _parse_pdf(path)
    if suffix == ".docx":
        return _parse_docx(path)
    raise ParseError("unsupported CV file type")
