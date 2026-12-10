from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

from ..config import settings

MAX_PAGES = 2_000
MAX_ROWS = 100_000
MAX_CHARS = 10_000_000


class ExtractionError(Exception):
    """Raised when a document cannot be turned into usable text."""


@dataclass
class ExtractedPage:
    page: int
    text: str
    section: str = ""


def _clean(text: str) -> str:
    text = text.replace("\x00", " ")
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _configure_tesseract() -> None:
    import pytesseract

    if settings.tesseract_cmd and Path(settings.tesseract_cmd).exists():
        pytesseract.pytesseract.tesseract_cmd = settings.tesseract_cmd


def extract_document(path: Path, mime_type: str) -> list[ExtractedPage]:
    suffix = path.suffix.lower()
    if suffix == ".pdf":
        pages = _extract_pdf(path)
    elif suffix == ".docx":
        pages = _extract_docx(path)
    elif suffix == ".xlsx":
        pages = _extract_xlsx(path)
    elif suffix in {".txt", ".md"}:
        pages = _extract_text(path)
    else:
        raise ExtractionError(f"Unsupported file type: {suffix or 'unknown'}")
    if sum(len(page.text) for page in pages) > MAX_CHARS:
        raise ExtractionError("This document contains too much text to index.")
    return pages


def _extract_pdf(path: Path) -> list[ExtractedPage]:
    import pymupdf
    import pytesseract
    from PIL import Image

    _configure_tesseract()
    pages: list[ExtractedPage] = []

    try:
        document = pymupdf.open(path)
    except Exception as exc:
        raise ExtractionError(f"Could not open this PDF: {exc}") from exc

    with document:
        if len(document) > MAX_PAGES:
            raise ExtractionError(f"This PDF has more than {MAX_PAGES} pages.")
        for index, page in enumerate(document):
            text = _clean(page.get_text("text"))
            if len(text) < 80:
                try:
                    pixmap = page.get_pixmap(dpi=200)
                    image = Image.frombytes("RGB", (pixmap.width, pixmap.height), pixmap.samples)
                    ocr_text = _clean(pytesseract.image_to_string(image))
                except pytesseract.TesseractNotFoundError as exc:
                    raise ExtractionError(
                        "This PDF looks scanned, but Tesseract OCR is not available. "
                        "Install it with `winget install UB-Mannheim.TesseractOCR`, then retry."
                    ) from exc
                except Exception:
                    ocr_text = ""
                if len(ocr_text) > len(text):
                    text = ocr_text
            if text:
                pages.append(ExtractedPage(page=index + 1, text=text, section=f"Page {index + 1}"))

    if not pages:
        raise ExtractionError(
            "No readable text was found in this PDF. Try a clearer scan or a digital copy."
        )
    return pages


def _extract_docx(path: Path) -> list[ExtractedPage]:
    from docx import Document as DocxDocument

    try:
        document = DocxDocument(str(path))
    except Exception as exc:
        raise ExtractionError(f"Could not read this Word document: {exc}") from exc

    parts: list[str] = []
    for paragraph in document.paragraphs:
        text = paragraph.text.strip()
        if text:
            parts.append(text)
    for table in document.tables:
        for row in table.rows:
            cells = [cell.text.strip() for cell in row.cells if cell.text.strip()]
            if cells:
                parts.append(" | ".join(cells))

    text = _clean("\n\n".join(parts))
    if not text:
        raise ExtractionError("This Word document has no readable text.")
    return [ExtractedPage(page=1, text=text, section="Document")]


def _extract_xlsx(path: Path) -> list[ExtractedPage]:
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(str(path), read_only=True, data_only=True)
    except Exception as exc:
        raise ExtractionError(f"Could not read this spreadsheet: {exc}") from exc

    pages: list[ExtractedPage] = []
    try:
        rows_seen = 0
        for index, sheet in enumerate(workbook.worksheets, start=1):
            lines: list[str] = []
            for row in sheet.iter_rows(values_only=True):
                rows_seen += 1
                if rows_seen > MAX_ROWS:
                    raise ExtractionError(f"This spreadsheet has more than {MAX_ROWS} rows.")
                values = [
                    str(value).strip() for value in row if value is not None and str(value).strip()
                ]
                if values:
                    lines.append(" | ".join(values))
            text = _clean("\n".join(lines))
            if text:
                pages.append(ExtractedPage(page=index, text=text, section=sheet.title))
    finally:
        workbook.close()

    if not pages:
        raise ExtractionError("This spreadsheet has no readable text.")
    return pages


def _extract_text(path: Path) -> list[ExtractedPage]:
    raw = path.read_bytes()
    if raw.startswith((b"\xff\xfe", b"\xfe\xff")) or b"\x00" in raw:
        encodings = ("utf-16", "utf-8-sig", "cp1252")
    else:
        encodings = ("utf-8-sig", "cp1252")

    for encoding in encodings:
        try:
            text = raw.decode(encoding)
            break
        except UnicodeDecodeError:
            continue
    else:
        raise ExtractionError("Could not decode this text file. Save it as UTF-8 and retry.")

    text = _clean(text)
    if not text:
        raise ExtractionError("This file is empty.")
    return [ExtractedPage(page=1, text=text, section="Document")]
