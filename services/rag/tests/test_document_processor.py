"""
Tests for DocumentProcessor class.
"""

import pytest
from rag_pipeline import DocumentProcessor, RAGConfig, Document


class TestDocumentProcessor:
    """Test cases for DocumentProcessor."""

    @pytest.fixture
    def processor(self):
        """Create a DocumentProcessor instance."""
        config = RAGConfig(
            chunk_size=500,
            chunk_overlap=100,
        )
        return DocumentProcessor(config)

    def test_extract_text_from_txt(self, processor):
        """Test text extraction from plain text."""
        content = b"Hello, this is a test document.\nIt has multiple lines."
        text = processor.extract_text(content, ".txt")

        assert "Hello" in text
        assert "test document" in text
        assert "multiple lines" in text

    def test_extract_text_from_markdown(self, processor):
        """Test text extraction from markdown."""
        content = b"# Title\n\nThis is **bold** and *italic* text.\n\n## Section\n\nMore content here."
        text = processor.extract_text(content, ".md")

        assert "Title" in text
        assert "bold" in text
        assert "Section" in text

    def test_chunk_text_basic(self, processor):
        """Test basic text chunking."""
        text = "First paragraph about topic A.\n\nSecond paragraph about topic B.\n\nThird paragraph about topic C."

        chunks = processor.chunk_text(
            text=text,
            document_id="test_doc",
            metadata={"filename": "test.txt"},
        )

        assert len(chunks) >= 1
        assert all(isinstance(chunk, Document) for chunk in chunks)
        assert all("test_doc" in chunk.id for chunk in chunks)

    def test_chunk_text_with_metadata(self, processor):
        """Test that metadata is preserved in chunks."""
        text = "Sample text content for testing."

        chunks = processor.chunk_text(
            text=text,
            document_id="test_doc",
            metadata={"filename": "test.txt", "session_id": "session123"},
        )

        assert len(chunks) >= 1
        assert chunks[0].metadata["filename"] == "test.txt"
        assert chunks[0].metadata["session_id"] == "session123"
        assert chunks[0].metadata["document_id"] == "test_doc"

    def test_chunk_text_respects_size(self, processor):
        """Test that chunks respect size limits."""
        # Create a long text
        long_text = " ".join(["This is sentence number {}.".format(i) for i in range(100)])

        chunks = processor.chunk_text(
            text=long_text,
            document_id="test_doc",
            metadata={},
        )

        # All chunks should be within size limit (with some tolerance for overlap)
        for chunk in chunks:
            assert len(chunk.content) <= processor.config.chunk_size + processor.config.chunk_overlap + 50

    def test_process_text_document(self, processor, sample_text_content):
        """Test full document processing."""
        content = sample_text_content.encode("utf-8")

        chunks, result = processor.process(
            content=content,
            filename="test.txt",
            document_id="test_doc",
        )

        assert result.success
        assert result.chunks_created > 0
        assert len(chunks) == result.chunks_created
        assert result.filename == "test.txt"

    def test_process_unsupported_file_type(self, processor):
        """Test handling of unsupported file types."""
        chunks, result = processor.process(
            content=b"binary data",
            filename="test.xyz",
        )

        assert not result.success
        assert result.error is not None
        assert "Unsupported" in result.error
        assert len(chunks) == 0

    def test_process_empty_content(self, processor):
        """Test handling of empty content."""
        chunks, result = processor.process(
            content=b"",
            filename="empty.txt",
        )

        assert not result.success
        assert result.chunks_created == 0

    def test_supported_extensions(self, processor):
        """Test that supported extensions are properly defined."""
        assert ".pdf" in processor.SUPPORTED_EXTENSIONS
        assert ".docx" in processor.SUPPORTED_EXTENSIONS
        assert ".txt" in processor.SUPPORTED_EXTENSIONS
        assert ".md" in processor.SUPPORTED_EXTENSIONS
        assert ".html" in processor.SUPPORTED_EXTENSIONS
        assert ".json" in processor.SUPPORTED_EXTENSIONS
        assert ".csv" in processor.SUPPORTED_EXTENSIONS
