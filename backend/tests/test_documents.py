from __future__ import annotations

import pytest

from app.config import settings


@pytest.fixture(autouse=True)
def _isolate_uploads(monkeypatch):
    settings.ensure_dirs()
    for path in settings.uploads_dir.iterdir():
        if path.is_file():
            path.unlink()
    monkeypatch.setattr("app.routers.documents.worker.enqueue", lambda doc_id: None)
    monkeypatch.setattr("app.routers.documents.delete_document_chunks", lambda doc_id: None)
    yield


def upload(
    client,
    name: str = "notes.txt",
    content: bytes = b"hello from the test suite",
    content_type: str = "text/plain",
    **form,
):
    return client.post(
        "/api/documents",
        files={"file": (name, content, content_type)},
        data=form,
    )


def test_upload_text_document(client) -> None:
    content = b"Project Atlas renews on March 14."
    response = upload(client, content=content)

    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "notes.txt"
    assert body["mime_type"] == "text/plain"
    assert body["size_bytes"] == len(content)
    assert body["status"] == "queued"
    assert body["page_count"] == 0
    assert len(list(settings.uploads_dir.iterdir())) == 1


def test_upload_rejects_duplicate_content(client) -> None:
    assert upload(client).status_code == 201

    duplicate = upload(client, name="copy.txt")
    assert duplicate.status_code == 409
    assert "notes.txt" in duplicate.json()["detail"]


def test_upload_rejects_unsupported_extension(client) -> None:
    response = upload(client, name="tool.exe", content=b"MZ")

    assert response.status_code == 415


def test_upload_rejects_empty_file(client) -> None:
    response = upload(client, content=b"")

    assert response.status_code == 422


def test_upload_rejects_fake_pdf(client) -> None:
    response = upload(client, name="fake.pdf", content=b"not a pdf", content_type="application/pdf")

    assert response.status_code == 415
    assert list(settings.uploads_dir.iterdir()) == []


def test_upload_sanitizes_filenames(client) -> None:
    response = upload(client, name="../../reports/summary.txt", content=b"one")

    assert response.status_code == 201
    assert response.json()["filename"] == "summary.txt"


def test_upload_accepts_collection(client) -> None:
    collection = client.post("/api/collections", json={"name": "Plans"}).json()

    response = upload(client, collection_id=collection["id"])

    assert response.status_code == 201
    assert response.json()["collection_id"] == collection["id"]

    listed = client.get("/api/documents", params={"collection_id": collection["id"]})
    assert [item["id"] for item in listed.json()] == [response.json()["id"]]


def test_upload_rejects_missing_collection(client) -> None:
    response = upload(client, collection_id="missing")

    assert response.status_code == 404


def test_document_file_can_be_previewed_and_downloaded(client) -> None:
    content = b"Preview this text."
    document = upload(client, content=content).json()

    preview = client.get(f"/api/documents/{document['id']}/file")
    assert preview.status_code == 200
    assert preview.content == content
    assert preview.headers["content-type"].startswith("text/plain")
    assert preview.headers["content-disposition"].startswith("inline")
    assert preview.headers["cache-control"] == "private, no-store"

    download = client.get(f"/api/documents/{document['id']}/file", params={"download": "1"})
    assert download.status_code == 200
    assert download.headers["content-disposition"].startswith("attachment")


def test_document_file_returns_404_when_missing(client, make_document) -> None:
    document = make_document(stored_name="missing.txt")

    response = client.get(f"/api/documents/{document.id}/file")

    assert response.status_code == 404


def test_delete_document_removes_the_file_and_scope(client, make_document) -> None:
    document = upload(client).json()
    conversation = client.post("/api/conversations", json={"document_ids": [document["id"]]}).json()

    assert client.delete(f"/api/documents/{document['id']}").status_code == 204

    assert client.get(f"/api/documents/{document['id']}").status_code == 404
    assert list(settings.uploads_dir.iterdir()) == []
    updated = client.get(f"/api/conversations/{conversation['id']}").json()
    assert updated["document_ids"] == []


def test_reprocess_requeues_a_finished_document(client, make_document) -> None:
    document = make_document(status="ready", page_count=3, chunk_count=4)

    response = client.post(f"/api/documents/{document.id}/reprocess")

    assert response.status_code == 202
    body = response.json()
    assert body["status"] == "queued"
    assert body["page_count"] == 0
    assert body["chunk_count"] == 0


def test_reprocess_rejects_a_running_document(client, make_document) -> None:
    document = make_document(status="processing")

    response = client.post(f"/api/documents/{document.id}/reprocess")

    assert response.status_code == 409


def test_reprocess_missing_document(client) -> None:
    assert client.post("/api/documents/missing/reprocess").status_code == 404


def test_document_list_filters_by_status(client) -> None:
    upload(client, content=b"first")
    upload(client, content=b"second")

    queued = client.get("/api/documents", params={"status": "queued"})
    ready = client.get("/api/documents", params={"status": "ready"})

    assert len(queued.json()) == 2
    assert ready.json() == []
