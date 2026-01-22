"""
Legacy Document Parser - Fallback when Unstructured is unavailable.

This module preserves the original document parsing logic from rag_pipeline.py
to ensure backward compatibility and graceful degradation.
"""

import io
import os
import logging
import platform
from typing import Dict, Any, Tuple

logger = logging.getLogger(__name__)


class LegacyDocumentParser:
    """
    Legacy document parser using pypdf, python-docx, and BeautifulSoup.
    
    Used as fallback when Unstructured.io is not available.
    """

    def extract_text(self, content: bytes, extension: str) -> Tuple[str, Dict[str, Any]]:
        """
        Extract text from document.
        
        Args:
            content: Raw document bytes
            extension: File extension (e.g., '.pdf')
            
        Returns:
            Tuple of (extracted_text, metadata)
        """
        ext = extension.lower()
        metadata = {"parser": "legacy", "extension": ext}

        if ext == '.pdf':
            text = self._extract_pdf(content)
            metadata["type"] = "pdf"
        elif ext in ['.docx', '.doc']:
            text = self._extract_docx(content)
            metadata["type"] = "docx"
        elif ext in ['.html', '.htm']:
            text = self._extract_html(content)
            metadata["type"] = "html"
        elif ext == '.csv':
            text = self._extract_csv(content)
            metadata["type"] = "csv"
        elif ext in ['.xlsx', '.xls']:
            text = self._extract_excel(content)
            metadata["type"] = "excel"
        elif ext in ['.pptx', '.ppt']:
            text = self._extract_pptx(content)
            metadata["type"] = "powerpoint"
        elif ext == '.md':
            text = content.decode('utf-8', errors='ignore')
            metadata["type"] = "markdown"
        else:
            text = content.decode('utf-8', errors='ignore')
            metadata["type"] = "text"

        metadata["char_count"] = len(text)
        return text, metadata

    def _extract_pdf(self, content: bytes) -> str:
        """Extract text from PDF. Falls back to OCR for scanned PDFs."""
        try:
            import pypdf
            reader = pypdf.PdfReader(io.BytesIO(content))
            text_parts = []
            pages_without_text = []

            logger.info(f"PDF has {len(reader.pages)} pages")

            # First try standard text extraction
            for i, page in enumerate(reader.pages):
                try:
                    text = page.extract_text()
                    if text and text.strip():
                        text_parts.append(text.strip())
                        logger.debug(f"Page {i+1}: extracted {len(text)} chars")
                    else:
                        pages_without_text.append(i)
                except Exception as page_err:
                    logger.warning(f"Page {i+1}: extraction error - {page_err}")
                    pages_without_text.append(i)

            # If most pages have no text, try OCR
            if len(pages_without_text) > len(reader.pages) * 0.5:
                logger.info(
                    f"PDF appears to be scanned "
                    f"({len(pages_without_text)}/{len(reader.pages)} pages without text). "
                    f"Attempting OCR..."
                )
                ocr_text = self._extract_pdf_ocr(content)
                if ocr_text:
                    return ocr_text
                logger.warning("OCR extraction failed or returned no text")

            result = "\n\n".join(text_parts)
            logger.info(f"Total extracted: {len(result)} chars from {len(text_parts)} pages")
            return result
        except ImportError:
            raise ImportError("pypdf not installed. Run: pip install pypdf")
        except Exception as e:
            logger.error(f"PDF extraction failed: {e}")
            raise

    def _extract_pdf_ocr(self, content: bytes) -> str:
        """Extract text from scanned PDF using OCR."""
        try:
            from pdf2image import convert_from_bytes
            import pytesseract

            # Configure Tesseract path for Windows
            if platform.system() == "Windows":
                tesseract_path = r"C:\Program Files\Tesseract-OCR\tesseract.exe"
                if os.path.exists(tesseract_path):
                    pytesseract.pytesseract.tesseract_cmd = tesseract_path

            logger.info("Converting PDF to images for OCR...")

            # Find poppler path for Windows
            poppler_path = None
            if platform.system() == "Windows":
                possible_paths = [
                    r"C:\Users\JIPL\AppData\Local\Microsoft\WinGet\Packages\oschwartz10612.Poppler_Microsoft.Winget.Source_8wekyb3d8bbwe\poppler-25.07.0\Library\bin",
                    r"C:\Program Files\poppler\Library\bin",
                    r"C:\Program Files\poppler\bin",
                ]
                for path in possible_paths:
                    if os.path.exists(path):
                        poppler_path = path
                        logger.info(f"Found poppler at: {path}")
                        break

            # Convert PDF pages to images
            try:
                if poppler_path:
                    images = convert_from_bytes(content, dpi=200, poppler_path=poppler_path)
                else:
                    images = convert_from_bytes(content, dpi=200)
            except Exception as e:
                logger.warning(f"pdf2image failed (poppler may not be installed): {e}")
                logger.info(
                    "Install poppler: winget install poppler (Windows) "
                    "or brew install poppler (Mac)"
                )
                return ""

            text_parts = []
            for i, image in enumerate(images):
                try:
                    text = pytesseract.image_to_string(image)
                    if text and text.strip():
                        text_parts.append(text.strip())
                        logger.debug(f"OCR Page {i+1}: extracted {len(text)} chars")
                    else:
                        logger.debug(f"OCR Page {i+1}: no text found")
                except Exception as ocr_err:
                    logger.warning(f"OCR Page {i+1}: error - {ocr_err}")
                    continue

            result = "\n\n".join(text_parts)
            logger.info(f"OCR extracted: {len(result)} chars from {len(text_parts)} pages")
            return result

        except ImportError as e:
            logger.warning(f"OCR dependencies not installed: {e}")
            logger.info("Install: pip install pytesseract pdf2image Pillow")
            logger.info("Also install Tesseract OCR: winget install tesseract (Windows)")
            return ""
        except Exception as e:
            logger.error(f"OCR extraction failed: {e}")
            return ""

    def _extract_docx(self, content: bytes) -> str:
        """Extract text from DOCX."""
        try:
            import docx
            doc = docx.Document(io.BytesIO(content))
            
            text_parts = []
            
            # Extract paragraphs
            for para in doc.paragraphs:
                if para.text.strip():
                    text_parts.append(para.text.strip())
            
            # Extract tables
            for table in doc.tables:
                table_text = []
                for row in table.rows:
                    row_text = []
                    for cell in row.cells:
                        if cell.text.strip():
                            row_text.append(cell.text.strip())
                    if row_text:
                        table_text.append(" | ".join(row_text))
                if table_text:
                    text_parts.append("\n".join(table_text))
            
            return "\n\n".join(text_parts)
        except ImportError:
            raise ImportError("python-docx not installed. Run: pip install python-docx")

    def _extract_html(self, content: bytes) -> str:
        """Extract text from HTML."""
        try:
            from bs4 import BeautifulSoup
            soup = BeautifulSoup(content, 'html.parser')
            
            # Remove script and style elements
            for script in soup(["script", "style"]):
                script.decompose()
            
            return soup.get_text(separator='\n', strip=True)
        except ImportError:
            import re
            text = content.decode('utf-8', errors='ignore')
            return re.sub(r'<[^>]+>', ' ', text)

    def _extract_csv(self, content: bytes) -> str:
        """Extract text from CSV."""
        try:
            import csv
            text_content = content.decode('utf-8', errors='ignore')
            reader = csv.reader(io.StringIO(text_content))
            
            rows = []
            for row in reader:
                rows.append(" | ".join(row))
            
            return "\n".join(rows)
        except Exception as e:
            logger.warning(f"CSV parsing failed: {e}")
            return content.decode('utf-8', errors='ignore')

    def _extract_excel(self, content: bytes) -> str:
        """Extract text from Excel files."""
        try:
            import openpyxl
            wb = openpyxl.load_workbook(io.BytesIO(content), data_only=True)
            
            text_parts = []
            for sheet_name in wb.sheetnames:
                sheet = wb[sheet_name]
                text_parts.append(f"=== Sheet: {sheet_name} ===")
                
                for row in sheet.iter_rows(values_only=True):
                    row_values = [str(cell) if cell is not None else "" for cell in row]
                    if any(row_values):
                        text_parts.append(" | ".join(row_values))
            
            return "\n".join(text_parts)
        except ImportError:
            logger.warning("openpyxl not installed. Run: pip install openpyxl")
            return ""
        except Exception as e:
            logger.error(f"Excel extraction failed: {e}")
            return ""

    def _extract_pptx(self, content: bytes) -> str:
        """Extract text from PowerPoint files."""
        try:
            from pptx import Presentation
            prs = Presentation(io.BytesIO(content))
            
            text_parts = []
            for i, slide in enumerate(prs.slides, 1):
                slide_text = [f"=== Slide {i} ==="]
                
                for shape in slide.shapes:
                    if hasattr(shape, "text") and shape.text.strip():
                        slide_text.append(shape.text.strip())
                    
                    # Extract table text
                    if shape.has_table:
                        table = shape.table
                        for row in table.rows:
                            row_text = []
                            for cell in row.cells:
                                if cell.text.strip():
                                    row_text.append(cell.text.strip())
                            if row_text:
                                slide_text.append(" | ".join(row_text))
                
                if len(slide_text) > 1:  # More than just the slide header
                    text_parts.append("\n".join(slide_text))
            
            return "\n\n".join(text_parts)
        except ImportError:
            logger.warning("python-pptx not installed. Run: pip install python-pptx")
            return ""
        except Exception as e:
            logger.error(f"PowerPoint extraction failed: {e}")
            return ""

