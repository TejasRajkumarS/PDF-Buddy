from __future__ import annotations

from sqlalchemy import func, select

from app.models import Message


def test_create_conversation_defaults(client) -> None:
    response = client.post("/api/conversations", json={})

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "New chat"
    assert body["collection_id"] is None
    assert body["document_ids"] == []


def test_create_conversation_with_scope(client, make_document) -> None:
    collection = client.post("/api/collections", json={"name": "Research"}).json()
    first = make_document(collection_id=collection["id"])
    second = make_document(collection_id=collection["id"])

    response = client.post(
        "/api/conversations",
        json={
            "title": "  Contract review  ",
            "collection_id": collection["id"],
            "document_ids": [first.id, second.id, first.id],
        },
    )

    assert response.status_code == 201
    body = response.json()
    assert body["title"] == "Contract review"
    assert body["collection_id"] == collection["id"]
    assert body["document_ids"] == [first.id, second.id]


def test_create_conversation_rejects_unknown_scope(client, make_document) -> None:
    document = make_document()

    missing_collection = client.post("/api/conversations", json={"collection_id": "missing"})
    missing_document = client.post(
        "/api/conversations", json={"document_ids": [document.id, "missing"]}
    )

    assert missing_collection.status_code == 404
    assert missing_document.status_code == 404


def test_conversation_scope_is_limited(client) -> None:
    response = client.post(
        "/api/conversations",
        json={"document_ids": [f"doc-{index}" for index in range(201)]},
    )

    assert response.status_code == 422


def test_update_conversation_scope(client, make_document) -> None:
    collection = client.post("/api/collections", json={"name": "Plans"}).json()
    document = make_document(collection_id=collection["id"])
    conversation = client.post("/api/conversations", json={}).json()

    renamed = client.patch(
        f"/api/conversations/{conversation['id']}", json={"title": "  New title  "}
    )
    assert renamed.status_code == 200
    assert renamed.json()["title"] == "New title"

    scoped = client.patch(
        f"/api/conversations/{conversation['id']}",
        json={"collection_id": collection["id"], "document_ids": [document.id]},
    )
    assert scoped.status_code == 200
    assert scoped.json()["collection_id"] == collection["id"]
    assert scoped.json()["document_ids"] == [document.id]

    cleared = client.patch(
        f"/api/conversations/{conversation['id']}",
        json={"collection_id": None, "document_ids": []},
    )
    assert cleared.status_code == 200
    assert cleared.json()["collection_id"] is None
    assert cleared.json()["document_ids"] == []


def test_update_conversation_rejects_bad_scope(client, make_document) -> None:
    conversation = client.post("/api/conversations", json={}).json()

    blank_title = client.patch(f"/api/conversations/{conversation['id']}", json={"title": "   "})
    bad_collection = client.patch(
        f"/api/conversations/{conversation['id']}", json={"collection_id": "missing"}
    )
    bad_document = client.patch(
        f"/api/conversations/{conversation['id']}", json={"document_ids": ["missing"]}
    )

    assert blank_title.status_code == 422
    assert bad_collection.status_code == 404
    assert bad_document.status_code == 404


def test_delete_conversation_removes_messages(client, session_factory, make_document) -> None:
    conversation = client.post("/api/conversations", json={}).json()
    with session_factory() as db:
        db.add(
            Message(
                conversation_id=conversation["id"],
                role="user",
                content="Hello",
                sources=[],
            )
        )
        db.commit()

    assert client.delete(f"/api/conversations/{conversation['id']}").status_code == 204

    with session_factory() as db:
        count = db.scalar(select(func.count()).select_from(Message))
    assert count == 0
    assert client.get(f"/api/conversations/{conversation['id']}").status_code == 404


def test_missing_conversation_returns_404(client) -> None:
    assert client.get("/api/conversations/missing").status_code == 404
    assert client.patch("/api/conversations/missing", json={"title": "x"}).status_code == 404
    assert client.delete("/api/conversations/missing").status_code == 404
