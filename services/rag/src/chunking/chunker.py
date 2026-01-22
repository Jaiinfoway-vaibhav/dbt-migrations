"""
Production-Ready Text Chunking with Multiple Strategies.

Provides:
- SemanticChunker: Uses embeddings to find natural semantic breakpoints
- RecursiveChunker: LangChain's RecursiveCharacterTextSplitter
- DocumentStructureChunker: Preserves document structure (headings, sections)
- Legacy paragraph-based chunking for backward compatibility
"""

import logging
import hashlib
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)


class ChunkingStrategy(str, Enum):
    """Available chunking strategies."""
    SEMANTIC = "semantic"  # Uses embeddings for semantic boundaries
    RECURSIVE = "recursive"  # LangChain RecursiveCharacterTextSplitter
    PARAGRAPH = "paragraph"  # Legacy paragraph-based
    STRUCTURE = "structure"  # Document structure-aware
    SENTENCE = "sentence"  # Sentence-based chunking


@dataclass
class ChunkerConfig:
    """Configuration for text chunking."""
    strategy: ChunkingStrategy = ChunkingStrategy.SEMANTIC
    chunk_size: int = 1000
    chunk_overlap: int = 200
    
    # Semantic chunking options
    semantic_breakpoint_threshold: str = "percentile"  # "percentile", "standard_deviation", "interquartile"
    semantic_breakpoint_percentile: int = 95
    
    # Sentence chunking options
    min_sentences_per_chunk: int = 2
    max_sentences_per_chunk: int = 10
    
    # Structure-aware options
    preserve_headings: bool = True
    max_heading_depth: int = 3
    
    # Embedding model for semantic chunking
    embedding_model: str = "all-MiniLM-L6-v2"


@dataclass
class TextChunk:
    """A chunk of text with metadata."""
    id: str
    content: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    start_index: int = 0
    end_index: int = 0


class BaseChunker(ABC):
    """Abstract base class for text chunkers."""
    
    @abstractmethod
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Split text into chunks."""
        pass


class TextChunker:
    """
    Main chunking interface that supports multiple strategies.
    
    Automatically selects the best available strategy based on
    installed dependencies and configuration.
    """
    
    def __init__(self, config: Optional[ChunkerConfig] = None):
        self.config = config or ChunkerConfig()
        self._chunker = self._create_chunker()
    
    def _create_chunker(self) -> BaseChunker:
        """Create the appropriate chunker based on strategy."""
        strategy = self.config.strategy
        
        if strategy == ChunkingStrategy.SEMANTIC:
            try:
                return SemanticChunker(self.config)
            except ImportError as e:
                logger.warning(f"Semantic chunking unavailable ({e}), falling back to recursive")
                return RecursiveChunker(self.config)
        
        elif strategy == ChunkingStrategy.RECURSIVE:
            return RecursiveChunker(self.config)
        
        elif strategy == ChunkingStrategy.STRUCTURE:
            return DocumentStructureChunker(self.config)
        
        elif strategy == ChunkingStrategy.SENTENCE:
            return SentenceChunker(self.config)
        
        else:  # PARAGRAPH (legacy)
            return ParagraphChunker(self.config)
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """
        Split text into chunks using the configured strategy.
        
        Args:
            text: The text to chunk
            document_id: Document identifier for chunk IDs
            metadata: Optional metadata to include in each chunk
            
        Returns:
            List of TextChunk objects
        """
        if not text.strip():
            return []
        
        chunks = self._chunker.chunk(text, document_id, metadata)
        
        logger.info(
            f"📄 Chunked document {document_id}: {len(chunks)} chunks "
            f"using {self.config.strategy.value} strategy"
        )
        
        return chunks


class SemanticChunker(BaseChunker):
    """
    Semantic chunking using embeddings to find natural breakpoints.
    
    Uses LangChain's SemanticChunker which:
    1. Splits text into sentences
    2. Computes embeddings for each sentence
    3. Finds breakpoints where semantic similarity drops
    """
    
    def __init__(self, config: ChunkerConfig):
        self.config = config
        self._chunker = None
        self._embeddings = None
        
        # Initialize embeddings and chunker
        self._init_chunker()
    
    def _init_chunker(self):
        """Initialize the semantic chunker."""
        try:
            from langchain_experimental.text_splitter import SemanticChunker as LCSemanticChunker
            
            # Try to use sentence-transformers embeddings
            try:
                from langchain_huggingface import HuggingFaceEmbeddings
                self._embeddings = HuggingFaceEmbeddings(
                    model_name=self.config.embedding_model
                )
                logger.info(f"Using HuggingFace embeddings: {self.config.embedding_model}")
            except ImportError:
                # Fallback to OpenAI embeddings if available
                try:
                    from langchain_openai import OpenAIEmbeddings
                    import os
                    
                    api_key = os.getenv("OPENAI_API_KEY")
                    if api_key and not api_key.startswith("your-"):
                        self._embeddings = OpenAIEmbeddings(api_key=api_key)
                        logger.info("Using OpenAI embeddings for semantic chunking")
                    else:
                        raise ImportError("No valid OpenAI API key")
                except (ImportError, Exception):
                    raise ImportError(
                        "No embedding model available for semantic chunking. "
                        "Install langchain-huggingface or langchain-openai"
                    )
            
            self._chunker = LCSemanticChunker(
                embeddings=self._embeddings,
                breakpoint_threshold_type=self.config.semantic_breakpoint_threshold,
            )
            
        except ImportError as e:
            raise ImportError(
                f"Semantic chunking requires langchain-experimental: {e}"
            )
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Chunk text using semantic similarity."""
        try:
            # Get chunks from LangChain semantic chunker
            lc_chunks = self._chunker.split_text(text)
            
            # Convert to our TextChunk format
            chunks = []
            current_position = 0
            
            for i, chunk_text in enumerate(lc_chunks):
                # Find position in original text
                try:
                    start_idx = text.index(chunk_text[:50], current_position)
                    end_idx = start_idx + len(chunk_text)
                    current_position = end_idx
                except ValueError:
                    start_idx = current_position
                    end_idx = start_idx + len(chunk_text)
                
                chunk_id = f"{document_id}_semantic_{i}"
                
                chunks.append(TextChunk(
                    id=chunk_id,
                    content=chunk_text,
                    metadata={
                        **(metadata or {}),
                        "document_id": document_id,
                        "chunk_index": i,
                        "chunking_strategy": "semantic",
                    },
                    start_index=start_idx,
                    end_index=end_idx,
                ))
            
            return chunks
            
        except Exception as e:
            logger.warning(f"Semantic chunking failed: {e}, falling back to recursive")
            fallback = RecursiveChunker(self.config)
            return fallback.chunk(text, document_id, metadata)


class RecursiveChunker(BaseChunker):
    """
    Recursive character text splitting using LangChain.
    
    Splits on multiple separators in order of priority:
    paragraphs -> sentences -> words -> characters
    """
    
    def __init__(self, config: ChunkerConfig):
        self.config = config
        self._init_splitter()
    
    def _init_splitter(self):
        """Initialize the recursive text splitter."""
        try:
            from langchain.text_splitter import RecursiveCharacterTextSplitter
            
            self._splitter = RecursiveCharacterTextSplitter(
                chunk_size=self.config.chunk_size,
                chunk_overlap=self.config.chunk_overlap,
                length_function=len,
                separators=["\n\n", "\n", ". ", " ", ""],
            )
        except ImportError:
            logger.warning("LangChain not available, using basic implementation")
            self._splitter = None
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Chunk text using recursive character splitting."""
        if self._splitter:
            lc_chunks = self._splitter.split_text(text)
        else:
            # Basic fallback implementation
            lc_chunks = self._basic_split(text)
        
        chunks = []
        current_position = 0
        
        for i, chunk_text in enumerate(lc_chunks):
            try:
                start_idx = text.index(chunk_text[:min(50, len(chunk_text))], current_position)
                end_idx = start_idx + len(chunk_text)
                current_position = max(current_position, end_idx - self.config.chunk_overlap)
            except ValueError:
                start_idx = current_position
                end_idx = start_idx + len(chunk_text)
            
            chunk_id = f"{document_id}_chunk_{i}"
            
            chunks.append(TextChunk(
                id=chunk_id,
                content=chunk_text,
                metadata={
                    **(metadata or {}),
                    "document_id": document_id,
                    "chunk_index": i,
                    "chunking_strategy": "recursive",
                },
                start_index=start_idx,
                end_index=end_idx,
            ))
        
        return chunks
    
    def _basic_split(self, text: str) -> List[str]:
        """Basic fallback splitting without LangChain."""
        chunks = []
        current_chunk = ""
        
        for paragraph in text.split("\n\n"):
            if len(current_chunk) + len(paragraph) > self.config.chunk_size:
                if current_chunk:
                    chunks.append(current_chunk.strip())
                current_chunk = paragraph
            else:
                current_chunk += "\n\n" + paragraph if current_chunk else paragraph
        
        if current_chunk:
            chunks.append(current_chunk.strip())
        
        return chunks


class DocumentStructureChunker(BaseChunker):
    """
    Structure-aware chunking that preserves document organization.
    
    Identifies headings, sections, and subsections to create
    chunks that respect document hierarchy.
    """
    
    def __init__(self, config: ChunkerConfig):
        self.config = config
        
        # Heading patterns (markdown-style and common formats)
        self.heading_patterns = [
            r'^#{1,6}\s+(.+)$',  # Markdown headings
            r'^(.+)\n[=\-]{3,}$',  # Underline headings
            r'^(?:Chapter|Section|Part)\s+\d+[:\.]?\s*(.+)?$',  # Numbered sections
        ]
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Chunk text while preserving document structure."""
        import re
        
        sections = []
        current_section = {"heading": None, "content": [], "level": 0}
        
        lines = text.split('\n')
        i = 0
        
        while i < len(lines):
            line = lines[i]
            
            # Check for markdown headings
            md_match = re.match(r'^(#{1,6})\s+(.+)$', line)
            if md_match:
                # Save current section
                if current_section["content"]:
                    sections.append(current_section)
                
                level = len(md_match.group(1))
                current_section = {
                    "heading": md_match.group(2),
                    "content": [],
                    "level": level,
                }
                i += 1
                continue
            
            # Check for underline headings
            if i + 1 < len(lines):
                next_line = lines[i + 1]
                if re.match(r'^[=]{3,}$', next_line):
                    if current_section["content"]:
                        sections.append(current_section)
                    current_section = {"heading": line, "content": [], "level": 1}
                    i += 2
                    continue
                elif re.match(r'^[-]{3,}$', next_line):
                    if current_section["content"]:
                        sections.append(current_section)
                    current_section = {"heading": line, "content": [], "level": 2}
                    i += 2
                    continue
            
            # Regular content line
            if line.strip():
                current_section["content"].append(line)
            
            i += 1
        
        # Don't forget the last section
        if current_section["content"]:
            sections.append(current_section)
        
        # Convert sections to chunks
        chunks = []
        for i, section in enumerate(sections):
            content_text = '\n'.join(section["content"])
            
            # Include heading in content if configured
            if self.config.preserve_headings and section["heading"]:
                heading_prefix = "#" * section["level"] + " " if section["level"] else ""
                content_text = f"{heading_prefix}{section['heading']}\n\n{content_text}"
            
            # Split large sections
            if len(content_text) > self.config.chunk_size:
                # Use recursive chunker for large sections
                sub_chunker = RecursiveChunker(self.config)
                sub_chunks = sub_chunker.chunk(
                    content_text,
                    f"{document_id}_section_{i}",
                    {
                        **(metadata or {}),
                        "section_heading": section["heading"],
                        "section_level": section["level"],
                    }
                )
                chunks.extend(sub_chunks)
            else:
                chunk_id = f"{document_id}_section_{i}"
                chunks.append(TextChunk(
                    id=chunk_id,
                    content=content_text,
                    metadata={
                        **(metadata or {}),
                        "document_id": document_id,
                        "chunk_index": i,
                        "section_heading": section["heading"],
                        "section_level": section["level"],
                        "chunking_strategy": "structure",
                    },
                ))
        
        # Re-number chunk indices
        for i, chunk in enumerate(chunks):
            chunk.metadata["chunk_index"] = i
        
        return chunks


class SentenceChunker(BaseChunker):
    """
    Sentence-based chunking using NLTK or spaCy.
    
    Groups sentences into chunks while respecting boundaries.
    """
    
    def __init__(self, config: ChunkerConfig):
        self.config = config
        self._sentence_splitter = None
        self._init_splitter()
    
    def _init_splitter(self):
        """Initialize sentence splitter."""
        try:
            import nltk
            try:
                nltk.data.find('tokenizers/punkt')
            except LookupError:
                nltk.download('punkt', quiet=True)
            self._sentence_splitter = "nltk"
        except ImportError:
            logger.warning("NLTK not available for sentence splitting")
            self._sentence_splitter = "basic"
    
    def _split_sentences(self, text: str) -> List[str]:
        """Split text into sentences."""
        if self._sentence_splitter == "nltk":
            import nltk
            return nltk.sent_tokenize(text)
        else:
            # Basic regex-based splitting
            import re
            sentences = re.split(r'(?<=[.!?])\s+', text)
            return [s.strip() for s in sentences if s.strip()]
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Chunk text by grouping sentences."""
        sentences = self._split_sentences(text)
        
        chunks = []
        current_sentences = []
        current_length = 0
        chunk_index = 0
        
        for sentence in sentences:
            sentence_len = len(sentence)
            
            # Check if adding this sentence would exceed chunk size
            if (current_length + sentence_len > self.config.chunk_size and 
                len(current_sentences) >= self.config.min_sentences_per_chunk):
                # Save current chunk
                chunk_text = ' '.join(current_sentences)
                chunk_id = f"{document_id}_sent_{chunk_index}"
                
                chunks.append(TextChunk(
                    id=chunk_id,
                    content=chunk_text,
                    metadata={
                        **(metadata or {}),
                        "document_id": document_id,
                        "chunk_index": chunk_index,
                        "sentence_count": len(current_sentences),
                        "chunking_strategy": "sentence",
                    },
                ))
                
                chunk_index += 1
                
                # Keep some sentences for overlap
                overlap_sentences = max(1, len(current_sentences) // 4)
                current_sentences = current_sentences[-overlap_sentences:]
                current_length = sum(len(s) for s in current_sentences)
            
            current_sentences.append(sentence)
            current_length += sentence_len
            
            # Check max sentences limit
            if len(current_sentences) >= self.config.max_sentences_per_chunk:
                chunk_text = ' '.join(current_sentences)
                chunk_id = f"{document_id}_sent_{chunk_index}"
                
                chunks.append(TextChunk(
                    id=chunk_id,
                    content=chunk_text,
                    metadata={
                        **(metadata or {}),
                        "document_id": document_id,
                        "chunk_index": chunk_index,
                        "sentence_count": len(current_sentences),
                        "chunking_strategy": "sentence",
                    },
                ))
                
                chunk_index += 1
                overlap_sentences = max(1, len(current_sentences) // 4)
                current_sentences = current_sentences[-overlap_sentences:]
                current_length = sum(len(s) for s in current_sentences)
        
        # Don't forget remaining sentences
        if current_sentences:
            chunk_text = ' '.join(current_sentences)
            chunk_id = f"{document_id}_sent_{chunk_index}"
            
            chunks.append(TextChunk(
                id=chunk_id,
                content=chunk_text,
                metadata={
                    **(metadata or {}),
                    "document_id": document_id,
                    "chunk_index": chunk_index,
                    "sentence_count": len(current_sentences),
                    "chunking_strategy": "sentence",
                },
            ))
        
        return chunks


class ParagraphChunker(BaseChunker):
    """
    Legacy paragraph-based chunking.
    
    Preserved for backward compatibility with existing code.
    """
    
    def __init__(self, config: ChunkerConfig):
        self.config = config
    
    def chunk(
        self,
        text: str,
        document_id: str,
        metadata: Optional[Dict[str, Any]] = None,
    ) -> List[TextChunk]:
        """Chunk text by paragraphs with size limits."""
        chunks = []
        paragraphs = text.split('\n\n')
        
        current_chunk = ""
        chunk_index = 0
        
        for para in paragraphs:
            para = para.strip()
            if not para:
                continue
            
            if len(current_chunk) + len(para) + 2 > self.config.chunk_size and current_chunk:
                # Save current chunk
                chunk_id = f"{document_id}_para_{chunk_index}"
                chunks.append(TextChunk(
                    id=chunk_id,
                    content=current_chunk.strip(),
                    metadata={
                        **(metadata or {}),
                        "document_id": document_id,
                        "chunk_index": chunk_index,
                        "chunking_strategy": "paragraph",
                    },
                ))
                chunk_index += 1
                
                # Keep overlap
                if self.config.chunk_overlap > 0 and len(current_chunk) > self.config.chunk_overlap:
                    current_chunk = current_chunk[-self.config.chunk_overlap:]
                else:
                    current_chunk = ""
            
            current_chunk += ("\n\n" if current_chunk else "") + para
        
        # Add final chunk
        if current_chunk.strip():
            chunk_id = f"{document_id}_para_{chunk_index}"
            chunks.append(TextChunk(
                id=chunk_id,
                content=current_chunk.strip(),
                metadata={
                    **(metadata or {}),
                    "document_id": document_id,
                    "chunk_index": chunk_index,
                    "chunking_strategy": "paragraph",
                },
            ))
        
        return chunks

