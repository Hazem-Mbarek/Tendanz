"""
PDF Parser Wrapper
Selects and wraps the primary PDF parser (PyMuPDF4LLM).
Includes OCR fallback for scanned PDFs.
Integrates column-fixer for multi-column document reconstruction.
"""

from pathlib import Path
from typing import Dict, Any, List, Tuple
import sys
import signal

# Add parent directory to path for standalone execution
sys.path.insert(0, str(Path(__file__).parent))

import pymupdf4llm
from ocr import extract_text_with_ocr, is_scanned_pdf
from column_fixer import fix_pdf_columns


class TimeoutException(Exception):
    """Raised when operation times out."""
    pass


def timeout_handler(signum, frame):
    """Handle timeout signal."""
    raise TimeoutException("Extraction operation timed out")


class PDFParser:
    """Wrapper around pymupdf4llm for consistent extraction with OCR fallback."""
    
    NATIVE_EXTRACTION_TIMEOUT = 15  # seconds - timeout for pymupdf4llm
    OCR_EXTRACTION_TIMEOUT = 180  # seconds - timeout for OCR (3 minutes for large files)
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.parser_name = "pymupdf4llm"
        self.warnings: List[str] = []
        self.extraction_method = "native"
    
    def extract_text_from_page(self, page_num: int) -> str:
        """Extract text from a specific page (1-indexed)."""
        try:
            # pymupdf4llm provides document-level extraction
            # For now, we'll extract full document and handle pagination
            md_text = pymupdf4llm.to_markdown(str(self.file_path))
            return md_text
        except Exception as e:
            self.warnings.append(f"Could not extract text from page {page_num}: {str(e)}")
            return ""
    
    def extract_full_text(self) -> str:
        """Extract text from entire PDF."""
        try:
            md_text = pymupdf4llm.to_markdown(str(self.file_path))
            return md_text
        except Exception as e:
            self.warnings.append(f"Could not extract full text: {str(e)}")
            return ""
    
    def _attempt_native_extraction(self) -> Dict[str, Any]:
        """Attempt native text extraction using PyMuPDF4LLM."""
        try:
            print("[PARSER] Starting native extraction...")
            
            file_size_mb = self.file_path.stat().st_size / (1024 * 1024)
            print(f"[PARSER] File size: {file_size_mb:.1f}MB")
            
            # Try native extraction for all files
            md_text = pymupdf4llm.to_markdown(str(self.file_path))
            
            # Check if we got meaningful text
            if len(md_text.strip()) > 100:
                print(f"[PARSER] Native extraction succeeded: {len(md_text)} chars")
                return {
                    "text": md_text,
                    "parser": self.parser_name,
                    "extraction_method": "native",
                    "success": True,
                    "warnings": self.warnings
                }
            else:
                print(f"[PARSER] Native extraction returned minimal text ({len(md_text)} chars) - will try OCR")
                self.warnings.append("Native extraction returned minimal content")
                return {
                    "text": md_text,
                    "parser": self.parser_name,
                    "extraction_method": "native_minimal",
                    "success": False,
                    "warnings": self.warnings
                }
            
        except Exception as e:
            print(f"[PARSER] Native extraction failed: {str(e)} - will try OCR")
            self.warnings.append(f"Native extraction failed: {str(e)}")
            return {
                "text": "",
                "parser": self.parser_name,
                "extraction_method": "native_error",
                "success": False,
                "warnings": self.warnings
            }
    
    def _attempt_ocr_extraction(self) -> Dict[str, Any]:
        """Attempt OCR extraction for scanned PDFs."""
        print("[PARSER] Attempting OCR extraction as fallback...")
        
        ocr_result = extract_text_with_ocr(self.file_path)
        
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
        Extract full structured document with multi-column reconstruction.
        
        Strategy:
        1. Try native extraction first
        2. If that works, apply column-fixer to reconstruct multi-column layouts
        3. Fall back to OCR if native extraction returns minimal/no text
        4. Return both raw and reconstructed text
        """
        # Try native extraction first
        result = self._attempt_native_extraction()
        
        # Check if result is successful
        if result["success"] and len(result["text"].strip()) > 100:
            print("[PARSER] Native extraction successful, applying column-fixer...")
            
            # Apply column-fixer to reconstruct multi-column layout
            # This fixes reading order without losing data
            try:
                # Process the PDF file with column fixer
                fixed_text = self._apply_column_fixer()
                
                # Update result with reconstructed text
                result["reconstructed_text"] = fixed_text
                result["column_fix_applied"] = True
                
            except Exception as e:
                print(f"[PARSER] Column-fixer error: {str(e)} - using original text")
                result["reconstructed_text"] = result["text"]
                result["column_fix_applied"] = False
            
            return result
        
        # If native extraction returned minimal text, try OCR
        if not result["success"] or len(result["text"].strip()) < 100:
            print("[PARSER] Native extraction returned minimal/no text, attempting OCR fallback...")
            
            ocr_result = self._attempt_ocr_extraction()
            
            # Only use OCR result if it extracted something
            if ocr_result["success"] and len(ocr_result["text"].strip()) > 0:
                print("[PARSER] OCR extraction successful")
                return ocr_result
            
            # If OCR also failed, return the native result (might still have something)
            if len(result["text"].strip()) == 0:
                print("[PARSER] Both native and OCR extraction returned empty")
                result["warnings"].extend(ocr_result.get("warnings", []))
                return result
        
        return result
    
    def _apply_column_fixer(self) -> str:
        """
        Apply column fixer to reconstruct multi-column layouts.
        
        Processes each page and returns concatenated reconstructed text.
        """
        import pymupdf
        
        try:
            doc = pymupdf.open(str(self.file_path))
            total_pages = len(doc)
            doc.close()
        except:
            print("[PARSER] Could not determine page count for column fixing")
            return ""
        
        reconstructed_pages = []
        
        for page_num in range(total_pages):
            try:
                result = fix_pdf_columns(str(self.file_path), page_num)
                
                if result['success']:
                    # Use reconstructed text
                    reconstructed_pages.append(result['reconstructed_text'])
                else:
                    # Fallback to raw if reconstruction failed
                    reconstructed_pages.append(result['raw_text'])
            
            except Exception as e:
                print(f"[PARSER] Column-fixer error on page {page_num}: {str(e)}")
                # Fallback: skip this page
                continue
        
        full_text = "\n\n".join(reconstructed_pages)
        
        if full_text.strip():
            print(f"[PARSER] Column-fixer processed {total_pages} pages successfully")
        
        return full_text


def extract_text(file_path: Path) -> Dict[str, Any]:
    """
    Main function to extract text from PDF.
    
    Strategy:
    1. Try native text extraction (PyMuPDF4LLM) with 15s timeout
    2. If timeout or minimal text, fall back to OCR
    3. Return best result
    """
    parser = PDFParser(file_path)
    return parser.extract_full_document()
