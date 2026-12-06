from types import SimpleNamespace

from fastapi.testclient import TestClient
from langchain_core.documents import Document

from app.api import routes
from app.main import app

client = TestClient(app)


def test_query_forwards_conversation_history(monkeypatch) -> None:
    observed = {}

    class FakeRetrievalService:
        def __init__(self, **_kwargs) -> None:
            pass

        def retrieve(self, _question: str, mode: str, k: int):
            assert mode == "hybrid"
            assert k == 5
            return [
                SimpleNamespace(
                    document=Document(
                        page_content="A useful passage.",
                        metadata={"file_name": "paper.pdf", "page": 0},
                    ),
                    score=0.1,
                )
            ]

    class FakeGenerationService:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate(self, question, documents, history):
            observed["question"] = question
            observed["history"] = history
            observed["documents"] = documents
            return "A grounded answer."

    monkeypatch.setattr(routes, "RetrievalService", FakeRetrievalService)
    monkeypatch.setattr(routes, "GenerationService", FakeGenerationService)

    response = client.post(
        "/api/query",
        json={
            "question": "Can you explain that further?",
            "history": [
                {"role": "user", "content": "What is the paper's main finding?"},
                {"role": "assistant", "content": "It reports a measurable improvement."},
            ],
        },
    )

    assert response.status_code == 200
    assert observed["question"] == "Can you explain that further?"
    assert observed["history"] == [
        ("user", "What is the paper's main finding?"),
        ("assistant", "It reports a measurable improvement."),
    ]
    assert len(observed["documents"]) == 1
    assert response.json()["answer"] == "A grounded answer."


def test_query_accepts_requests_without_history(monkeypatch) -> None:
    observed = {}

    class FakeRetrievalService:
        def __init__(self, **_kwargs) -> None:
            pass

        def retrieve(self, _question: str, **_kwargs):
            return []

    class FakeGenerationService:
        def __init__(self, **_kwargs) -> None:
            pass

        def generate(self, _question, _documents, history):
            observed["history"] = history
            return "An answer."

    monkeypatch.setattr(routes, "RetrievalService", FakeRetrievalService)
    monkeypatch.setattr(routes, "GenerationService", FakeGenerationService)

    response = client.post("/api/query", json={"question": "What is the result?"})

    assert response.status_code == 200
    assert observed["history"] == []


def test_query_rejects_more_than_eight_history_messages() -> None:
    response = client.post(
        "/api/query",
        json={
            "question": "What is the result?",
            "history": [{"role": "user", "content": "Earlier question"}] * 9,
        },
    )

    assert response.status_code == 422
