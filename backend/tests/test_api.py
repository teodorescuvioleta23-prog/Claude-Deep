"""Tests for FastAPI API endpoints.

Defines the API routes inline (mirroring backend/app.py) to avoid
import-time side effects: the real app module instantiates RAGSystem,
mounts static files from ../frontend, and reads .env — none of which
exist in the test environment.
"""

import pytest
from unittest.mock import MagicMock, AsyncMock, patch
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from pydantic import BaseModel
from typing import List, Optional


# ---------------------------------------------------------------------------
# Minimal app that mirrors the real endpoints without import side effects
# ---------------------------------------------------------------------------

class QueryRequest(BaseModel):
    query: str
    session_id: Optional[str] = None

class SourceItem(BaseModel):
    text: str
    link: Optional[str] = None

class QueryResponse(BaseModel):
    answer: str
    sources: List[SourceItem]
    session_id: str

class CourseStats(BaseModel):
    total_courses: int
    course_titles: List[str]


# Shared mock that fixtures will configure per-test
_mock_rag = MagicMock()


def _build_test_app() -> FastAPI:
    app = FastAPI()

    @app.post("/api/query", response_model=QueryResponse)
    async def query_documents(request: QueryRequest):
        try:
            session_id = request.session_id
            if not session_id:
                session_id = _mock_rag.session_manager.create_session()
            answer, sources = _mock_rag.query(request.query, session_id)
            return QueryResponse(answer=answer, sources=sources, session_id=session_id)
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    @app.get("/api/courses", response_model=CourseStats)
    async def get_course_stats():
        try:
            analytics = _mock_rag.get_course_analytics()
            return CourseStats(
                total_courses=analytics["total_courses"],
                course_titles=analytics["course_titles"],
            )
        except Exception as e:
            raise HTTPException(status_code=500, detail=str(e))

    return app


# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------

@pytest.fixture(autouse=True)
def reset_mock_rag():
    """Reset the shared mock before each test."""
    global _mock_rag
    _mock_rag = MagicMock()
    yield


@pytest.fixture
def client():
    app = _build_test_app()
    return TestClient(app)


# ---------------------------------------------------------------------------
# /api/query tests
# ---------------------------------------------------------------------------

class TestQueryEndpoint:

    def test_successful_query(self, client):
        _mock_rag.session_manager.create_session.return_value = "sess_abc"
        _mock_rag.query.return_value = (
            "Machine learning is a subset of AI.",
            [{"text": "Intro to ML - Lesson 1", "link": "https://example.com/1"}],
        )

        resp = client.post("/api/query", json={"query": "What is ML?"})

        assert resp.status_code == 200
        data = resp.json()
        assert data["answer"] == "Machine learning is a subset of AI."
        assert data["session_id"] == "sess_abc"
        assert len(data["sources"]) == 1
        assert data["sources"][0]["text"] == "Intro to ML - Lesson 1"

    def test_query_with_existing_session(self, client):
        _mock_rag.query.return_value = ("Follow-up answer", [])

        resp = client.post(
            "/api/query", json={"query": "Tell me more", "session_id": "existing_123"}
        )

        assert resp.status_code == 200
        assert resp.json()["session_id"] == "existing_123"
        _mock_rag.query.assert_called_once_with("Tell me more", "existing_123")

    def test_query_no_sources(self, client):
        _mock_rag.session_manager.create_session.return_value = "s1"
        _mock_rag.query.return_value = ("I don't have information on that.", [])

        resp = client.post("/api/query", json={"query": "Unknown topic"})

        assert resp.status_code == 200
        assert resp.json()["sources"] == []

    def test_query_missing_body(self, client):
        resp = client.post("/api/query")
        assert resp.status_code == 422  # Pydantic validation error

    def test_query_empty_string(self, client):
        _mock_rag.session_manager.create_session.return_value = "s1"
        _mock_rag.query.return_value = ("Please ask a question.", [])

        resp = client.post("/api/query", json={"query": ""})

        assert resp.status_code == 200

    def test_query_internal_error_returns_500(self, client):
        _mock_rag.session_manager.create_session.return_value = "s1"
        _mock_rag.query.side_effect = RuntimeError("ChromaDB connection failed")

        resp = client.post("/api/query", json={"query": "test"})

        assert resp.status_code == 500
        assert "ChromaDB connection failed" in resp.json()["detail"]

    def test_query_response_schema(self, client):
        """Verify all expected fields are present in the response."""
        _mock_rag.session_manager.create_session.return_value = "s1"
        _mock_rag.query.return_value = (
            "Answer",
            [{"text": "Source", "link": None}],
        )

        resp = client.post("/api/query", json={"query": "test"})
        data = resp.json()

        assert set(data.keys()) == {"answer", "sources", "session_id"}
        assert set(data["sources"][0].keys()) == {"text", "link"}


# ---------------------------------------------------------------------------
# /api/courses tests
# ---------------------------------------------------------------------------

class TestCoursesEndpoint:

    def test_get_courses(self, client):
        _mock_rag.get_course_analytics.return_value = {
            "total_courses": 3,
            "course_titles": ["Intro to ML", "Deep Learning", "NLP Basics"],
        }

        resp = client.get("/api/courses")

        assert resp.status_code == 200
        data = resp.json()
        assert data["total_courses"] == 3
        assert len(data["course_titles"]) == 3
        assert "NLP Basics" in data["course_titles"]

    def test_get_courses_empty(self, client):
        _mock_rag.get_course_analytics.return_value = {
            "total_courses": 0,
            "course_titles": [],
        }

        resp = client.get("/api/courses")

        assert resp.status_code == 200
        assert resp.json()["total_courses"] == 0
        assert resp.json()["course_titles"] == []

    def test_get_courses_internal_error(self, client):
        _mock_rag.get_course_analytics.side_effect = RuntimeError("DB error")

        resp = client.get("/api/courses")

        assert resp.status_code == 500
        assert "DB error" in resp.json()["detail"]
