"""
Pytest configuration and fixtures for RAG service tests.
"""

import os
import sys
import pytest
import asyncio
from pathlib import Path

# Add src to path
src_path = Path(__file__).parent.parent / "src"
sys.path.insert(0, str(src_path))

# Set test environment variables
os.environ["VECTOR_STORE_TYPE"] = "chroma"
os.environ["CHROMA_USE_HTTP"] = "false"
os.environ["USE_RAY"] = "false"
os.environ["USE_RABBITMQ"] = "false"
os.environ["ENABLE_KNOWLEDGE_GRAPH"] = "false"
os.environ["CACHE_ENABLED"] = "false"


@pytest.fixture(scope="session")
def event_loop():
    """Create an instance of the default event loop for the test session."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
def sample_pdf_content():
    """Sample PDF-like content for testing."""
    return b"%PDF-1.4\nSample PDF content for testing\n"


@pytest.fixture
def sample_text_content():
    """Sample text content for testing."""
    return """
    This is a sample document about artificial intelligence.

    Machine learning is a subset of AI that enables systems to learn from data.
    Deep learning uses neural networks with many layers.

    Natural language processing (NLP) allows computers to understand human language.
    Computer vision enables machines to interpret visual information.

    Key applications include:
    - Healthcare diagnostics
    - Autonomous vehicles
    - Financial forecasting
    - Content recommendation
    """


@pytest.fixture
def sample_chunks():
    """Sample document chunks for testing."""
    from rag_pipeline import Document

    return [
        Document(
            id="doc1_chunk_0",
            content="Machine learning is a subset of AI.",
            metadata={"document_id": "doc1", "chunk_index": 0, "filename": "test.txt"},
        ),
        Document(
            id="doc1_chunk_1",
            content="Deep learning uses neural networks.",
            metadata={"document_id": "doc1", "chunk_index": 1, "filename": "test.txt"},
        ),
        Document(
            id="doc1_chunk_2",
            content="NLP allows computers to understand language.",
            metadata={"document_id": "doc1", "chunk_index": 2, "filename": "test.txt"},
        ),
    ]


@pytest.fixture
def mock_embedding():
    """Mock embedding vector."""
    import numpy as np
    return np.random.rand(384).astype(np.float32).tolist()
