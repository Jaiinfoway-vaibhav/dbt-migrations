"""
Tests for RAG API endpoints.
"""

import pytest
from fastapi.testclient import TestClient
from unittest.mock import Mock, AsyncMock, patch
import sys
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))


@pytest.fixture
def mock_pipeline():
    """Create a mock pipeline."""
    pipeline = Mock()
    pipeline.get_stats = AsyncMock(return_value={
        "total_chunks": 100,
        "collection": "test_collection",
        "ray_enabled": False,
        "rabbitmq_enabled": False,
    })
    pipeline.ray_available = False
    pipeline.rabbitmq = None
    return pipeline


@pytest.fixture
def client(mock_pipeline):
    """Create test client with mocked pipeline."""
    with patch.dict("sys.modules", {"api.main": Mock()}):
        # Import here to avoid initialization issues
        from api.main import app

        # Set the global pipeline
        import api.main as main_module
        main_module.pipeline = mock_pipeline

        with TestClient(app) as client:
            yield client


class TestHealthEndpoints:
    """Test health check endpoints."""

    def test_health_check(self, client, mock_pipeline):
        """Test basic health check."""
        response = client.get("/health")

        assert response.status_code == 200
        data = response.json()
        assert data["status"] in ["healthy", "degraded"]
        assert "service" in data

    def test_api_health_check(self, client, mock_pipeline):
        """Test /api/health endpoint."""
        response = client.get("/api/health")

        assert response.status_code == 200
        data = response.json()
        assert data["service"] == "intellibooks-rag"


class TestStatsEndpoint:
    """Test statistics endpoint."""

    def test_get_stats(self, client, mock_pipeline):
        """Test getting stats."""
        response = client.get("/api/rag/stats")

        assert response.status_code == 200
        data = response.json()
        assert "status" in data


class TestQueryEndpoints:
    """Test query endpoints."""

    def test_query_requires_body(self, client):
        """Test that query requires a request body."""
        response = client.post("/api/rag/query")

        assert response.status_code == 422  # Validation error

    def test_search_requires_body(self, client):
        """Test that search requires a request body."""
        response = client.post("/api/rag/search")

        assert response.status_code == 422  # Validation error


class TestDocumentEndpoints:
    """Test document management endpoints."""

    def test_list_documents(self, client, mock_pipeline):
        """Test listing documents."""
        response = client.get("/api/rag/documents")

        # Should work even without database
        assert response.status_code in [200, 503]

    def test_get_document_not_found(self, client):
        """Test getting non-existent document."""
        response = client.get("/api/rag/documents/nonexistent")

        # Should return 404 or 503 if no database
        assert response.status_code in [404, 503]


class TestUploadEndpoint:
    """Test document upload endpoint."""

    def test_upload_requires_file(self, client):
        """Test that upload requires a file."""
        response = client.post("/api/rag/upload")

        assert response.status_code == 422  # Validation error

    def test_upload_with_session(self, client, mock_pipeline):
        """Test upload with session ID."""
        mock_pipeline.ingest_document = AsyncMock(return_value=Mock(
            success=True,
            document_id="test_doc",
            filename="test.txt",
            chunks_created=5,
            processing_time_ms=100,
            error=None,
        ))

        response = client.post(
            "/api/rag/upload",
            files={"file": ("test.txt", b"Test content", "text/plain")},
            data={"session_id": "test_session"},
        )

        # Should work or return 503 if pipeline not ready
        assert response.status_code in [200, 503]
