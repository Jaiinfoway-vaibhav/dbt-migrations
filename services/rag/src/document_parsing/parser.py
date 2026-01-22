"""
Production-Ready Document Parser using Unstructured.io.

This module provides robust document parsing with:
- Support for PDFs, DOCX, HTML, images, CSV, and more
- Table extraction and preservation
- OCR for scanned documents
- Image description extraction
- Metadata extraction
- Graceful fallback to legacy parser if Unstructured is unavailable
"""

import io
import logging
import hashlib
import time
from pathlib import Path
from typing import List, Optional, Dict, Any, Tuple
from dataclasses import dataclass, field
from enum import Enum

logger = logging.getLogger(__name__)


class ElementType(str, Enum):
    """Types of elements extracted from documents."""
    TITLE = "title"
    NARRATIVE_TEXT = "narrative_text"
    LIST_ITEM = "list_item"
    TABLE = "table"
    IMAGE = "image"
    HEADER = "header"
    FOOTER = "footer"
    PAGE_BREAK = "page_break"
    FORMULA = "formula"
    CODE = "code"
    CAPTION = "caption"
    UNKNOWN = "unknown"


@dataclass
class ParsedElement:
    """A single element extracted from a document."""
    type: ElementType
    text: str
    metadata: Dict[str, Any] = field(default_factory=dict)
    page_number: Optional[int] = None
    coordinates: Optional[Dict[str, float]] = None  # bounding box
    parent_id: Optional[str] = None  # for hierarchical elements


@dataclass
class ParsedDocument:
    """Result of parsing a document."""
    elements: List[ParsedElement]
    text: str  # Combined text from all elements
    metadata: Dict[str, Any]
    filename: str
    file_type: str
    page_count: int = 0
    has_tables: bool = False
    has_images: bool = False
    parsing_time_ms: float = 0
    parser_used: str = "unstructured"  # or "legacy"


@dataclass
class ParserConfig:
    """Configuration for document parsing."""
    # OCR settings
    ocr_enabled: bool = True
    ocr_languages: List[str] = field(default_factory=lambda: ["eng"])
    
    # Table extraction
    extract_tables: bool = True
    infer_table_structure: bool = True
    
    # Image handling
    extract_images: bool = True
    extract_image_descriptions: bool = False  # Requires vision model
    
    # PDF specific
    pdf_strategy: str = "auto"  # "auto", "fast", "hi_res", "ocr_only"
    pdf_infer_layout: bool = True
    
    # Chunking preferences (for later phases)
    include_page_breaks: bool = True
    preserve_whitespace: bool = False
    
    # Performance
    max_file_size_mb: int = 100
    timeout_seconds: int = 300


# Check if Unstructured is available
UNSTRUCTURED_AVAILABLE = False
try:
    from unstructured.partition.auto import partition
    from unstructured.partition.pdf import partition_pdf
    from unstructured.partition.docx import partition_docx
    from unstructured.partition.html import partition_html
    from unstructured.partition.text import partition_text
    from unstructured.partition.csv import partition_csv
    from unstructured.partition.xlsx import partition_xlsx
    from unstructured.partition.pptx import partition_pptx
    from unstructured.partition.image import partition_image
    from unstructured.partition.md import partition_md
    from unstructured.documents.elements import (
        Title, NarrativeText, ListItem, Table, Image,
        Header, Footer, PageBreak, Formula, Text
    )
    UNSTRUCTURED_AVAILABLE = True
    logger.info("✅ Unstructured.io library available - using production document parser")
except ImportError as e:
    logger.warning(f"⚠️ Unstructured.io not available ({e}), will use legacy parser as fallback")


class UnstructuredDocumentParser:
    """
    Production-ready document parser using Unstructured.io.
    
    Features:
    - Handles PDFs (including scanned), DOCX, HTML, images, CSV, XLSX, PPTX
    - Extracts tables with structure preservation
    - OCR support for scanned documents
    - Metadata extraction (author, dates, etc.)
    - Graceful degradation to legacy parser if Unstructured unavailable
    """
    
    SUPPORTED_EXTENSIONS = {
        '.pdf': 'pdf',
        '.docx': 'docx',
        '.doc': 'docx',
        '.txt': 'text',
        '.md': 'markdown',
        '.html': 'html',
        '.htm': 'html',
        '.csv': 'csv',
        '.xlsx': 'excel',
        '.xls': 'excel',
        '.pptx': 'powerpoint',
        '.ppt': 'powerpoint',
        '.png': 'image',
        '.jpg': 'image',
        '.jpeg': 'image',
        '.tiff': 'image',
        '.bmp': 'image',
        '.json': 'json',
        '.xml': 'xml',
        '.rtf': 'rtf',
        '.odt': 'odt',
        '.epub': 'epub',
    }

    def __init__(self, config: Optional[ParserConfig] = None):
        self.config = config or ParserConfig()
        self._legacy_parser = None
        
        if not UNSTRUCTURED_AVAILABLE:
            logger.warning("Initializing with legacy parser fallback")
            from .legacy_parser import LegacyDocumentParser
            self._legacy_parser = LegacyDocumentParser()

    def is_supported(self, filename: str) -> bool:
        """Check if file type is supported."""
        ext = Path(filename).suffix.lower()
        return ext in self.SUPPORTED_EXTENSIONS

    def get_file_type(self, filename: str) -> str:
        """Get the file type from extension."""
        ext = Path(filename).suffix.lower()
        return self.SUPPORTED_EXTENSIONS.get(ext, "unknown")

    async def parse(
        self,
        content: bytes,
        filename: str,
        extra_metadata: Optional[Dict[str, Any]] = None,
    ) -> ParsedDocument:
        """
        Parse a document and extract structured elements.
        
        Args:
            content: Raw document bytes
            filename: Original filename (used for type detection)
            extra_metadata: Additional metadata to include
            
        Returns:
            ParsedDocument with extracted elements and text
        """
        start_time = time.time()
        ext = Path(filename).suffix.lower()
        file_type = self.get_file_type(filename)
        
        # Check file size
        file_size_mb = len(content) / (1024 * 1024)
        if file_size_mb > self.config.max_file_size_mb:
            raise ValueError(
                f"File size ({file_size_mb:.1f}MB) exceeds maximum "
                f"({self.config.max_file_size_mb}MB)"
            )
        
        if not self.is_supported(filename):
            raise ValueError(f"Unsupported file type: {ext}")
        
        # Use Unstructured if available, otherwise fall back to legacy
        if UNSTRUCTURED_AVAILABLE:
            elements, metadata = await self._parse_with_unstructured(
                content, filename, ext
            )
            parser_used = "unstructured"
        else:
            elements, metadata = await self._parse_with_legacy(content, filename, ext)
            parser_used = "legacy"
        
        # Combine all text
        text_parts = [e.text for e in elements if e.text.strip()]
        combined_text = "\n\n".join(text_parts)
        
        # Merge with extra metadata
        if extra_metadata:
            metadata.update(extra_metadata)
        
        # Determine document properties
        has_tables = any(e.type == ElementType.TABLE for e in elements)
        has_images = any(e.type == ElementType.IMAGE for e in elements)
        page_numbers = [e.page_number for e in elements if e.page_number]
        page_count = max(page_numbers) if page_numbers else 1
        
        parsing_time = (time.time() - start_time) * 1000
        
        logger.info(
            f"📄 Parsed {filename}: {len(elements)} elements, "
            f"{len(combined_text)} chars, {page_count} pages, "
            f"tables={has_tables}, images={has_images}, "
            f"parser={parser_used}, time={parsing_time:.0f}ms"
        )
        
        return ParsedDocument(
            elements=elements,
            text=combined_text,
            metadata=metadata,
            filename=filename,
            file_type=file_type,
            page_count=page_count,
            has_tables=has_tables,
            has_images=has_images,
            parsing_time_ms=parsing_time,
            parser_used=parser_used,
        )

    async def _parse_with_unstructured(
        self,
        content: bytes,
        filename: str,
        ext: str,
    ) -> Tuple[List[ParsedElement], Dict[str, Any]]:
        """Parse document using Unstructured.io."""
        import tempfile
        import os
        
        # Unstructured works best with files, so we write to temp file
        with tempfile.NamedTemporaryFile(
            delete=False,
            suffix=ext,
        ) as tmp_file:
            tmp_file.write(content)
            tmp_path = tmp_file.name
        
        try:
            # Select appropriate partition function and options
            partition_kwargs = self._get_partition_kwargs(ext)
            
            # Parse document
            raw_elements = partition(tmp_path, **partition_kwargs)
            
            # Convert to our format
            elements = self._convert_elements(raw_elements)
            
            # Extract metadata
            metadata = self._extract_metadata(raw_elements, filename)
            
            return elements, metadata
            
        finally:
            # Clean up temp file
            try:
                os.unlink(tmp_path)
            except:
                pass

    def _get_partition_kwargs(self, ext: str) -> Dict[str, Any]:
        """Get partition function kwargs based on file type and config."""
        kwargs = {}
        
        # PDF-specific options
        if ext == '.pdf':
            kwargs["strategy"] = self.config.pdf_strategy
            kwargs["infer_table_structure"] = self.config.infer_table_structure
            
            if self.config.ocr_enabled:
                kwargs["languages"] = self.config.ocr_languages
        
        # Image-specific options
        if ext in ['.png', '.jpg', '.jpeg', '.tiff', '.bmp']:
            if self.config.ocr_enabled:
                kwargs["languages"] = self.config.ocr_languages
        
        # Common options
        kwargs["include_page_breaks"] = self.config.include_page_breaks
        
        return kwargs

    def _convert_elements(self, raw_elements: List[Any]) -> List[ParsedElement]:
        """Convert Unstructured elements to our ParsedElement format."""
        elements = []
        
        for raw in raw_elements:
            # Map Unstructured element types to our types
            if hasattr(raw, 'category'):
                elem_type = self._map_element_type(raw.category)
            else:
                elem_type = self._map_element_type(type(raw).__name__)
            
            # Extract text
            text = str(raw) if raw else ""
            
            # Extract metadata from element
            elem_metadata = {}
            if hasattr(raw, 'metadata'):
                meta = raw.metadata
                if hasattr(meta, 'to_dict'):
                    elem_metadata = meta.to_dict()
                elif isinstance(meta, dict):
                    elem_metadata = meta
            
            # Extract page number
            page_number = None
            if hasattr(raw, 'metadata') and hasattr(raw.metadata, 'page_number'):
                page_number = raw.metadata.page_number
            
            # Extract coordinates (bounding box)
            coordinates = None
            if hasattr(raw, 'metadata') and hasattr(raw.metadata, 'coordinates'):
                coords = raw.metadata.coordinates
                if coords:
                    coordinates = {
                        'x1': coords.points[0][0] if coords.points else None,
                        'y1': coords.points[0][1] if coords.points else None,
                        'x2': coords.points[2][0] if len(coords.points) > 2 else None,
                        'y2': coords.points[2][1] if len(coords.points) > 2 else None,
                    }
            
            # Extract parent_id for hierarchical elements
            parent_id = None
            if hasattr(raw, 'metadata') and hasattr(raw.metadata, 'parent_id'):
                parent_id = raw.metadata.parent_id
            
            elements.append(ParsedElement(
                type=elem_type,
                text=text,
                metadata=elem_metadata,
                page_number=page_number,
                coordinates=coordinates,
                parent_id=parent_id,
            ))
        
        return elements

    def _map_element_type(self, raw_type: str) -> ElementType:
        """Map Unstructured element types to our ElementType enum."""
        type_mapping = {
            'Title': ElementType.TITLE,
            'NarrativeText': ElementType.NARRATIVE_TEXT,
            'ListItem': ElementType.LIST_ITEM,
            'Table': ElementType.TABLE,
            'Image': ElementType.IMAGE,
            'Header': ElementType.HEADER,
            'Footer': ElementType.FOOTER,
            'PageBreak': ElementType.PAGE_BREAK,
            'Formula': ElementType.FORMULA,
            'CodeSnippet': ElementType.CODE,
            'FigureCaption': ElementType.CAPTION,
            'Text': ElementType.NARRATIVE_TEXT,
            'UncategorizedText': ElementType.NARRATIVE_TEXT,
        }
        return type_mapping.get(raw_type, ElementType.UNKNOWN)

    def _extract_metadata(
        self,
        raw_elements: List[Any],
        filename: str,
    ) -> Dict[str, Any]:
        """Extract document-level metadata from elements."""
        metadata = {
            "filename": filename,
            "element_count": len(raw_elements),
        }
        
        # Try to extract document-level metadata from first element
        if raw_elements and hasattr(raw_elements[0], 'metadata'):
            meta = raw_elements[0].metadata
            
            # Common metadata fields
            for field in ['file_directory', 'last_modified', 'filetype', 
                         'page_number', 'languages', 'emphasized_texts']:
                if hasattr(meta, field):
                    value = getattr(meta, field)
                    if value is not None:
                        metadata[field] = value
        
        return metadata

    async def _parse_with_legacy(
        self,
        content: bytes,
        filename: str,
        ext: str,
    ) -> Tuple[List[ParsedElement], Dict[str, Any]]:
        """Fallback to legacy parser when Unstructured is unavailable."""
        if self._legacy_parser is None:
            from .legacy_parser import LegacyDocumentParser
            self._legacy_parser = LegacyDocumentParser()
        
        text, metadata = self._legacy_parser.extract_text(content, ext)
        
        # Convert to single narrative element
        elements = [
            ParsedElement(
                type=ElementType.NARRATIVE_TEXT,
                text=text,
                metadata=metadata,
                page_number=1,
            )
        ]
        
        return elements, metadata

    def extract_tables(self, document: ParsedDocument) -> List[Dict[str, Any]]:
        """Extract all tables from a parsed document."""
        tables = []
        for i, element in enumerate(document.elements):
            if element.type == ElementType.TABLE:
                tables.append({
                    "index": i,
                    "text": element.text,
                    "page": element.page_number,
                    "metadata": element.metadata,
                })
        return tables

    def extract_text_by_page(self, document: ParsedDocument) -> Dict[int, str]:
        """Extract text grouped by page number."""
        pages: Dict[int, List[str]] = {}
        
        for element in document.elements:
            page = element.page_number or 1
            if page not in pages:
                pages[page] = []
            if element.text.strip():
                pages[page].append(element.text)
        
        return {page: "\n\n".join(texts) for page, texts in pages.items()}

    def get_document_structure(self, document: ParsedDocument) -> List[Dict[str, Any]]:
        """Get document structure (headings, sections) for better chunking."""
        structure = []
        current_section = None
        
        for element in document.elements:
            if element.type == ElementType.TITLE:
                if current_section:
                    structure.append(current_section)
                current_section = {
                    "title": element.text,
                    "page": element.page_number,
                    "content": [],
                }
            elif current_section is not None:
                current_section["content"].append({
                    "type": element.type.value,
                    "text": element.text[:100] + "..." if len(element.text) > 100 else element.text,
                })
        
        if current_section:
            structure.append(current_section)
        
        return structure

