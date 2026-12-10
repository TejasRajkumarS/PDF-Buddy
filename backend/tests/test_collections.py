from __future__ import annotations


def test_collection_lifecycle(client) -> None:
    created = client.post(
        "/api/collections", json={"name": "  Research  ", "description": "Papers"}
    )
    assert created.status_code == 201
    body = created.json()
    assert body["name"] == "Research"
    assert body["description"] == "Papers"
    assert body["document_count"] == 0
    collection_id = body["id"]

    listed = client.get("/api/collections")
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [collection_id]

    updated = client.patch(
        f"/api/collections/{collection_id}", json={"name": "Reading", "description": None}
    )
    assert updated.status_code == 200
    assert updated.json()["name"] == "Reading"
    assert updated.json()["description"] is None

    deleted = client.delete(f"/api/collections/{collection_id}")
    assert deleted.status_code == 204
    assert client.get("/api/collections").json() == []


def test_collection_names_are_unique_case_insensitively(client) -> None:
    assert client.post("/api/collections", json={"name": "Research"}).status_code == 201

    duplicate = client.post("/api/collections", json={"name": " research "})
    assert duplicate.status_code == 409

    other = client.post("/api/collections", json={"name": "Notes"}).json()
    rename = client.patch(f"/api/collections/{other['id']}", json={"name": "RESEARCH"})
    assert rename.status_code == 409


def test_collection_name_cannot_be_blank(client) -> None:
    response = client.post("/api/collections", json={"name": "   "})

    assert response.status_code == 422


def test_missing_collection_returns_404(client) -> None:
    assert client.patch("/api/collections/missing", json={"name": "New"}).status_code == 404
    assert client.delete("/api/collections/missing").status_code == 404


def test_deleting_a_collection_keeps_conversation_scope(client, make_document) -> None:
    collection = client.post("/api/collections", json={"name": "Contracts"}).json()
    first = make_document(collection_id=collection["id"], filename="first.txt")
    second = make_document(collection_id=collection["id"], filename="second.txt")
    conversation = client.post(
        "/api/conversations", json={"collection_id": collection["id"]}
    ).json()

    assert client.delete(f"/api/collections/{collection['id']}").status_code == 204

    updated = client.get(f"/api/conversations/{conversation['id']}").json()
    assert updated["collection_id"] is None
    assert sorted(updated["document_ids"]) == sorted([first.id, second.id])

    documents = client.get("/api/documents").json()
    assert {item["id"] for item in documents} == {first.id, second.id}
