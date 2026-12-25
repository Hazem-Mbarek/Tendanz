"""
PDF Parser Wrapper — Docling-based extraction
Primary method: Docling (neural layout models, semantic structure)
Fallback: OCR for unreadable PDFs
"""

from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
import sys
import signal

# Add parent directory to path for standalone execution
sys.path.insert(0, str(Path(__file__).parent))

try:
    from docling.document_converter import DocumentConverter
    DOCLING_AVAILABLE = True
except ImportError:
    DOCLING_AVAILABLE = False
    print("[PARSER] Warning: Docling not installed. Install with: pip install docling")

from ocr import extract_text_with_ocr, is_scanned_pdf


class TimeoutException(Exception):
    """Raised when operation times out."""
    pass


def timeout_handler(signum, frame):
    """Handle timeout signal."""
    raise TimeoutException("Extraction operation timed out")


class PDFParser:
    """Wrapper around Docling for text extraction with OCR fallback."""
    
    DOCLING_EXTRACTION_TIMEOUT = 30  # seconds
    OCR_EXTRACTION_TIMEOUT = 180  # seconds - timeout for OCR (3 minutes for large files)
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.parser_name = "docling"
        self.warnings: List[str] = []
        self.extraction_method = "docling"
        
        if DOCLING_AVAILABLE:
            self.converter = DocumentConverter()
        else:
            self.converter = None
    
    def extract_text_from_page(self, page_num: int) -> str:
        """Extract text from a specific page (1-indexed)."""
        try:
            if not DOCLING_AVAILABLE or not self.converter:
                self.warnings.append("Docling not available for page extraction")
                return ""
            
            # Docling processes full document, extract from markdown
            result = self.converter.convert(str(self.file_path))
            doc = result.document
            md_text = doc.export_to_markdown()
            
            # Simple page split (Docling markdown doesn't have page markers by default)
            # This is a limitation of markdown export - consider using doc.pages directly if needed
            return md_text
        except Exception as e:
            self.warnings.append(f"Could not extract text from page {page_num}: {str(e)}")
            return ""
    
    def extract_full_text(self) -> str:
        """Extract text from entire PDF using Docling."""
        try:
            if not DOCLING_AVAILABLE or not self.converter:
                self.warnings.append("Docling not available for text extraction")
                return ""
            
            result = self.converter.convert(str(self.file_path))
            doc = result.document
            md_text = doc.export_to_markdown()
            return md_text
        except Exception as e:
            self.warnings.append(f"Could not extract full text: {str(e)}")
            return ""
    
    def _attempt_native_extraction(self) -> Dict[str, Any]:
        """Attempt text extraction using Docling (primary method)."""
        try:
            if not DOCLING_AVAILABLE or not self.converter:
                self.warnings.append("Docling not available")
                return {
                    "text": "",
                    "parser": "docling",
                    "extraction_method": "docling_unavailable",
                    "success": False,
                    "warnings": self.warnings
                }
            
            file_size_mb = self.file_path.stat().st_size / (1024 * 1024)
            print(f"[DOCLING] Starting extraction on {self.file_path.name} ({file_size_mb:.1f}MB)")
            
            # Convert using Docling
            result = self.converter.convert(str(self.file_path))
            doc = result.document
            md_text = doc.export_to_markdown()
            
            # Check if we got meaningful text
            if len(md_text.strip()) > 100:
                print(f"[DOCLING] OK Extraction succeeded: {len(md_text):,} chars")
                return {
                    "text": md_text,
                    "parser": "docling",
                    "extraction_method": "docling",
                    "success": True,
                    "warnings": self.warnings
                }
            else:
                print(f"[DOCLING] WARN Minimal text extracted ({len(md_text)} chars) - will try OCR")
                self.warnings.append("Docling extraction returned minimal content")
                return {
                    "text": md_text,
                    "parser": "docling",
                    "extraction_method": "docling_minimal",
                    "success": False,
                    "warnings": self.warnings
                }
            
        except Exception as e:
            print(f"[DOCLING] FAIL Extraction failed: {str(e)}")
            self.warnings.append(f"Docling extraction failed: {str(e)}")
            return {
                "text": "",
                "parser": "docling",
                "extraction_method": "docling_error",
                "success": False,
                "warnings": self.warnings
            }
    
    def _attempt_ocr_extraction(self) -> Dict[str, Any]:
        """Attempt OCR extraction for unreadable PDFs (fallback)."""
        print("[OCR-FALLBACK] Attempting OCR extraction...")
        
        ocr_result = extract_text_with_ocr(self.file_path)
        
        if ocr_result.get("success"):
            print(f"[OCR-FALLBACK] OK OCR extraction succeeded: {len(ocr_result.get('text', '')):,} chars")
        else:
            print(f"[OCR-FALLBACK] FAIL OCR extraction failed")
        
        return {
            "text": ocr_result.get("text", ""),
            "parser": "ocr",
            "extraction_method": ocr_result.get("extraction_method", "ocr_failed"),
            "success": ocr_result.get("success", False),
            "warnings": ocr_result.get("warnings", []),
            "ocr_pages_processed": ocr_result.get("pages_processed", 0),
            "ocr_pages_failed": ocr_result.get("pages_failed", 0),
            "ocr_total_pages": ocr_result.get("total_pages", 0)
        }
    
    def extract_full_document(self) -> Dict[str, Any]:
        """
        Extract full document using Docling.
        
        Strategy:
        1. Try Docling extraction first (neural layout models, semantic structure)
        2. Fall back to OCR if Docling returns minimal/no text or fails
        3. Return structured result with extraction metadata
        """
        # Try Docling extraction first
        result = self._attempt_native_extraction()
        
        # Check if result is successful
        if result["success"] and len(result["text"].strip()) > 100:
            return result
        
        # If Docling extraction returned minimal text, try OCR
        if not result["success"] or len(result["text"].strip()) < 100:
            ocr_result = self._attempt_ocr_extraction()
            
            # Only use OCR result if it extracted something
            if ocr_result["success"] and len(ocr_result["text"].strip()) > 0:
                return ocr_result
            
            # If OCR also failed, return the Docling result (might still have something)
            if len(result["text"].strip()) == 0:
                result["warnings"].extend(ocr_result.get("warnings", []))
                return result
        
        return result


def extract_text(file_path: Path) -> Dict[str, Any]:
    """
    Main function to extract text from PDF using Docling.
    
    Strategy:
    1. Docling (neural layout models, semantic structure) — primary
    2. OCR fallback if Docling returns minimal/no text
    3. Return same format as before for pipeline compatibility
    
    Returns:
    {
        "text": str,              # Extracted markdown text
        "parser": str,            # "docling"
        "extraction_method": str, # "docling", "ocr", etc.
        "success": bool,          # True if extraction succeeded
        "warnings": List[str]     # Any warnings during extraction
    }
    """
    parser = PDFParser(file_path)
    return parser.extract_full_document()
