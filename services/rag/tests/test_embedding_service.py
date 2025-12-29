"""
Tests for EmbeddingService class.
"""

import pytest
import numpy as np
from rag_pipeline import EmbeddingService, FallbackEmbedder


class TestEmbeddingService:
    """Test cases for EmbeddingService."""

    def test_singleton_pattern(self):
        """Test that EmbeddingService follows singleton pattern."""
        service1 = EmbeddingService("all-MiniLM-L6-v2")
        service2 = EmbeddingService("all-MiniLM-L6-v2")

        assert service1 is service2

    def test_encode_single_text(self):
        """Test encoding a single text."""
        service = EmbeddingService()

        embedding = service.encode_single("Hello, world!")

        assert isinstance(embedding, np.ndarray)
        assert embedding.shape == (384,)  # Default model dimension

    def test_encode_multiple_texts(self):
        """Test encoding multiple texts."""
        service = EmbeddingService()

        texts = ["First text", "Second text", "Third text"]
        embeddings = service.encode(texts)

        assert isinstance(embeddings, np.ndarray)
        assert embeddings.shape == (3, 384)

    def test_embeddings_are_normalized(self):
        """Test that embeddings are roughly normalized."""
        service = EmbeddingService()

        embedding = service.encode_single("Test text")
        norm = np.linalg.norm(embedding)

        # Should be close to 1 (normalized) or at least reasonable
        assert 0.5 < norm < 2.0


class TestFallbackEmbedder:
    """Test cases for FallbackEmbedder."""

    def test_encode_single_text(self):
        """Test fallback embedder with single text."""
        embedder = FallbackEmbedder(dim=384)

        embeddings = embedder.encode(["Hello, world!"])

        assert isinstance(embeddings, np.ndarray)
        assert embeddings.shape == (1, 384)

    def test_encode_multiple_texts(self):
        """Test fallback embedder with multiple texts."""
        embedder = FallbackEmbedder(dim=384)

        texts = ["First", "Second", "Third"]
        embeddings = embedder.encode(texts)

        assert embeddings.shape == (3, 384)

    def test_deterministic_for_same_text(self):
        """Test that same text produces same embedding."""
        embedder = FallbackEmbedder(dim=384)

        emb1 = embedder.encode(["Test text"])
        emb2 = embedder.encode(["Test text"])

        np.testing.assert_array_equal(emb1, emb2)

    def test_different_texts_different_embeddings(self):
        """Test that different texts produce different embeddings."""
        embedder = FallbackEmbedder(dim=384)

        emb1 = embedder.encode(["First text"])
        emb2 = embedder.encode(["Second text"])

        assert not np.allclose(emb1, emb2)

    def test_embeddings_are_normalized(self):
        """Test that fallback embeddings are normalized."""
        embedder = FallbackEmbedder(dim=384)

        embedding = embedder.encode(["Test"])[0]
        norm = np.linalg.norm(embedding)

        np.testing.assert_almost_equal(norm, 1.0, decimal=5)
