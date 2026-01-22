"""
Production-Ready Document Parsing Module.

Provides robust document parsing using Unstructured.io with fallback support.
Handles PDFs, DOCX, HTML, images, tables, and complex layouts.
"""

from .parser import (
    UnstructuredDocumentParser,
    ParsedDocument,
    ParsedElement,
    ElementType,
    ParserConfig,
)
from .legacy_parser import LegacyDocumentParser

__all__ = [
    "UnstructuredDocumentParser",
    "ParsedDocument",
    "ParsedElement",
    "ElementType",
    "ParserConfig",
    "LegacyDocumentParser",
]

