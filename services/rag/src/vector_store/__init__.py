"""Vector Store module.

Supports both ChromaDB and PostgreSQL pgvector backends.
The backend can be selected via the VECTOR_STORE_TYPE environment variable:
- "pgvector" (default) - Uses PostgreSQL with pgvector extension
- "chroma" - Uses ChromaDB (HTTP or persistent mode)
"""

import os

# Determine which vector store to use based on environment
VECTOR_STORE_TYPE = os.getenv("VECTOR_STORE_TYPE", "pgvector").lower()

# Import the appropriate vector store
if VECTOR_STORE_TYPE == "chroma":
    from .chroma_store import ChromaVectorStore as VectorStore, Document, SearchResult
else:
    # Default to pgvector
    from .pgvector_store import PgVectorStore as VectorStore, Document, SearchResult

# Also export specific implementations for explicit usage
from .chroma_store import ChromaVectorStore  # noqa: E402
from .pgvector_store import PgVectorStore  # noqa: E402

__all__ = [
    "VectorStore",       # Default vector store based on env
    "ChromaVectorStore", # Explicit ChromaDB store
    "PgVectorStore",     # Explicit pgvector store
    "Document",
    "SearchResult",
    "VECTOR_STORE_TYPE",
]
