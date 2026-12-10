from __future__ import annotations

import pytest

from app.ingestion.extract import ExtractionError, extract_document


def test_extract_utf8_text(tmp_path) -> None:
    path = tmp_path / "notes.txt"
    path.write_text("Hello from a text file.", encoding="utf-8")

    pages = extract_document(path, "text/plain")

    assert len(pages) == 1
    assert pages[0].page == 1
    assert pages[0].text == "Hello from a text file."


def test_extract_text_with_bom_and_windows_encoding(tmp_path) -> None:
    bom_path = tmp_path / "bom.txt"
    bom_path.write_bytes(b"\xef\xbb\xbf" + "café".encode())
    windows_path = tmp_path / "windows.txt"
    windows_path.write_bytes("café au lait".encode("cp1252"))
    utf16_path = tmp_path / "utf16.txt"
    utf16_path.write_bytes("Hello UTF-16".encode("utf-16"))

    assert extract_document(bom_path, "text/plain")[0].text == "café"
    assert extract_document(windows_path, "text/plain")[0].text == "café au lait"
    assert extract_document(utf16_path, "text/plain")[0].text == "Hello UTF-16"


def test_extract_rejects_empty_and_unsupported_files(tmp_path) -> None:
    empty = tmp_path / "empty.txt"
    empty.write_bytes(b"")
    unsupported = tmp_path / "data.csv"
    unsupported.write_text("a,b", encoding="utf-8")

    with pytest.raises(ExtractionError):
        extract_document(empty, "text/plain")
    with pytest.raises(ExtractionError):
        extract_document(unsupported, "text/csv")


def test_extract_markdown(tmp_path) -> None:
    path = tmp_path / "guide.md"
    path.write_text("# Guide\n\nA short note.", encoding="utf-8")

    pages = extract_document(path, "text/markdown")

    assert pages[0].text == "# Guide\n\nA short note."


def test_extract_docx_paragraphs_and_tables(tmp_path) -> None:
    from docx import Document as DocxDocument

    path = tmp_path / "brief.docx"
    document = DocxDocument()
    document.add_paragraph("First paragraph.")
    document.add_paragraph("Second paragraph.")
    table = document.add_table(rows=2, cols=2)
    table.cell(0, 0).text = "Name"
    table.cell(0, 1).text = "Value"
    table.cell(1, 0).text = "Renewal"
    table.cell(1, 1).text = "March 14"
    document.save(path)

    pages = extract_document(
        path, "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    )

    assert len(pages) == 1
    assert pages[0].section == "Document"
    assert "First paragraph." in pages[0].text
    assert "Name | Value" in pages[0].text
    assert "Renewal | March 14" in pages[0].text


def test_extract_xlsx_uses_sheets_as_pages(tmp_path) -> None:
    from openpyxl import Workbook

    path = tmp_path / "plan.xlsx"
    workbook = Workbook()
    summary = workbook.active
    summary.title = "Summary"
    summary.append(["Item", "Value"])
    summary.append(["Renewal", "March 14"])
    notes = workbook.create_sheet("Notes")
    notes.append(["Owner", "Dana"])
    workbook.save(path)

    pages = extract_document(
        path, "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
    )

    assert [page.page for page in pages] == [1, 2]
    assert [page.section for page in pages] == ["Summary", "Notes"]
    assert "Renewal | March 14" in pages[0].text
    assert "Owner | Dana" in pages[1].text


def test_extract_pdf_page_text(tmp_path) -> None:
    import pymupdf

    path = tmp_path / "sample.pdf"
    document = pymupdf.open()
    for number in (1, 2):
        page = document.new_page()
        page.insert_text(
            (72, 72),
            f"Page {number} has enough digital text to skip OCR and read normally. " * 2,
        )
    document.save(path)
    document.close()

    pages = extract_document(path, "application/pdf")

    assert [page.page for page in pages] == [1, 2]
    assert "Page 1 has enough digital text" in pages[0].text
    assert "Page 2 has enough digital text" in pages[1].text
