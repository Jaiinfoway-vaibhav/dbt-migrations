"""Vector Store module.

Uses PostgreSQL with pgvector extension for vector similarity search.
"""

# Always use pgvector
from .pgvector_store import PgVectorStore as VectorStore, Document, SearchResult
from .pgvector_store import PgVectorStore  # noqa: E402

__all__ = [
    "VectorStore",       # pgvector store
    "PgVectorStore",     # Explicit pgvector store
    "Document",
    "SearchResult",
]
