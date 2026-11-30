from fastapi.testclient import TestClient

from app.main import app

client = TestClient(app)


def test_health() -> None:
    response = client.get("/api/health")

    assert response.status_code == 200
    assert response.json() == {"status": "ok"}


def test_ingest_endpoint(monkeypatch) -> None:
    from app.api import routes
    from app.ingestion.pipeline import IngestionResult

    def fake_ingest_pdfs(**_kwargs):
        return IngestionResult(
            files_found=2,
            files_loaded=2,
            pages_loaded=36,
            chunks_created=159,
        )

    monkeypatch.setattr(routes, "ingest_pdfs", fake_ingest_pdfs)

    response = client.post("/api/ingest")

    assert response.status_code == 200
    assert response.json() == {
        "files_found": 2,
        "files_loaded": 2,
        "pages_loaded": 36,
        "chunks_created": 159,
    }
