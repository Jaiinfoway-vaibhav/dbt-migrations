"""
Production-Ready Text Chunking Module.

Provides multiple chunking strategies:
- Semantic chunking (using embeddings to find natural breakpoints)
- Recursive character chunking (LangChain default)
- Paragraph-based chunking (legacy)
- Document structure-aware chunking
"""

from .chunker import (
    ChunkingStrategy,
    ChunkerConfig,
    TextChunker,
    SemanticChunker,
    RecursiveChunker,
    DocumentStructureChunker,
)

__all__ = [
    "ChunkingStrategy",
    "ChunkerConfig",
    "TextChunker",
    "SemanticChunker",
    "RecursiveChunker",
    "DocumentStructureChunker",
]

