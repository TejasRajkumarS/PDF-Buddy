from __future__ import annotations


def test_health_reports_database_and_key(client) -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    body = response.json()
    assert body["status"] == "ok"
    assert body["database"] == "ok"
    assert "api_key_set" not in body


def test_stats_start_at_zero(client) -> None:
    response = client.get("/api/stats")

    assert response.status_code == 200
    assert response.json() == {
        "documents": 0,
        "conversations": 0,
        "pages": 0,
        "chunks": 0,
        "storage_bytes": 0,
    }
