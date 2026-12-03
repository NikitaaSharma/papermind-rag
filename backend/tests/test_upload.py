from fastapi.testclient import TestClient

from app.api import routes
from app.ingestion.pipeline import IngestionResult
from app.main import app

client = TestClient(app)
PDF_CONTENT = b"%PDF-1.7\ntechnical paper"


def test_upload_saves_pdf_and_indexes_library(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(routes.settings, "data_dir", str(tmp_path))
    ingestion_calls = []

    def fake_ingest_pdfs(**kwargs):
        ingestion_calls.append(kwargs)
        return IngestionResult(
            files_found=1,
            files_loaded=1,
            pages_loaded=4,
            chunks_created=12,
        )

    monkeypatch.setattr(routes, "ingest_pdfs", fake_ingest_pdfs)

    response = client.post(
        "/api/upload",
        files={"file": ("../technical-paper.pdf", PDF_CONTENT, "application/pdf")},
    )

    assert response.status_code == 200
    assert response.json() == {
        "filename": "technical-paper.pdf",
        "files_found": 1,
        "files_loaded": 1,
        "pages_loaded": 4,
        "chunks_created": 12,
    }
    assert (tmp_path / "technical-paper.pdf").read_bytes() == PDF_CONTENT
    assert ingestion_calls[0]["data_dir"] == tmp_path


def test_upload_keeps_existing_file_when_name_is_reused(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(routes.settings, "data_dir", str(tmp_path))

    def fake_ingest_pdfs(**kwargs):
        assert kwargs["data_dir"] == tmp_path
        return IngestionResult(1, 1, 1, 1)

    monkeypatch.setattr(
        routes,
        "ingest_pdfs",
        fake_ingest_pdfs,
    )

    first_response = client.post(
        "/api/upload",
        files={"file": ("paper.pdf", PDF_CONTENT, "application/pdf")},
    )
    second_response = client.post(
        "/api/upload",
        files={"file": ("paper.pdf", b"%PDF-1.7\nsecond paper", "application/pdf")},
    )

    assert first_response.status_code == 200
    assert second_response.status_code == 200
    assert second_response.json()["filename"].startswith("paper-")
    assert (tmp_path / "paper.pdf").read_bytes() == PDF_CONTENT


def test_upload_rejects_non_pdf(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(routes.settings, "data_dir", str(tmp_path))

    response = client.post(
        "/api/upload",
        files={"file": ("notes.txt", b"not a PDF", "text/plain")},
    )

    assert response.status_code == 415
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_invalid_pdf_content(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(routes.settings, "data_dir", str(tmp_path))

    response = client.post(
        "/api/upload",
        files={"file": ("paper.pdf", b"not a PDF", "application/pdf")},
    )

    assert response.status_code == 400
    assert list(tmp_path.iterdir()) == []


def test_upload_rejects_pdf_over_size_limit(monkeypatch, tmp_path) -> None:
    monkeypatch.setattr(routes.settings, "data_dir", str(tmp_path))
    monkeypatch.setattr(routes, "MAX_PDF_SIZE_BYTES", 8)

    response = client.post(
        "/api/upload",
        files={"file": ("paper.pdf", PDF_CONTENT, "application/pdf")},
    )

    assert response.status_code == 413
    assert list(tmp_path.iterdir()) == []
