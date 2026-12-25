"""
OCR Module - Fallback for scanned PDFs
Extracts text from image-based PDFs using RapidOCR or Tesseract
"""

from pathlib import Path
from typing import Dict, Any, List, Tuple
import pymupdf


class OCRProcessor:
    """Processes scanned PDFs with OCR."""
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.warnings: List[str] = []
        self.ocr_engine = None
        self._detect_ocr_engine()
    
    def _detect_ocr_engine(self) -> str:
        """Detect available OCR engine."""
        try:
            import rapidocr
            self.ocr_engine = "rapidocr"
            print("[OCR] RapidOCR detected and available")
            return "rapidocr"
        except ImportError:
            try:
                import pytesseract
                self.ocr_engine = "tesseract"
                print("[OCR] RapidOCR not found, using Tesseract")
                return "tesseract"
            except ImportError:
                self.ocr_engine = None
                self.warnings.append("No OCR engine available (install rapidocr or pytesseract)")
                print("[OCR] WARNING: No OCR engine available")
                return None
    
    def _ocr_with_rapidocr(self, image_bytes: bytes) -> str:
        """Extract text using RapidOCR."""
        try:
            from rapidocr import RapidOCR
            import cv2
            import numpy as np
            
            # Initialize RapidOCR if not already done
            if not hasattr(self, '_rapidocr_instance'):
                self._rapidocr_instance = RapidOCR()
            
            # Convert bytes to numpy array
            nparr = np.frombuffer(image_bytes, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            if img is None:
                return ""
            
            # Run OCR - returns RapidOCROutput namedtuple
            result = self._rapidocr_instance(img)
            
            # Extract text from result
            if result is None or result.txts is None:
                return ""
            
            # result.txts is a tuple/list of text strings
            text_lines = [txt for txt in result.txts if txt and txt.strip()]
            
            return "\n".join(text_lines)
        
        except Exception as e:
            self.warnings.append(f"RapidOCR error: {str(e)}")
            return ""
    
    def _ocr_with_tesseract(self, image_bytes: bytes) -> str:
        """Extract text using Tesseract."""
        try:
            from PIL import Image
            import pytesseract
            import io
            
            # Convert bytes to PIL Image
            img = Image.open(io.BytesIO(image_bytes))
            
            # Run OCR
            text = pytesseract.image_to_string(img, lang='fra')
            return text
        
        except Exception as e:
            self.warnings.append(f"Tesseract error: {str(e)}")
            return ""
    
    def _ocr_page(self, page_image_bytes: bytes) -> str:
        """Extract text from page image using available OCR engine."""
        if self.ocr_engine == "rapidocr":
            return self._ocr_with_rapidocr(page_image_bytes)
        elif self.ocr_engine == "tesseract":
            return self._ocr_with_tesseract(page_image_bytes)
        else:
            self.warnings.append("No OCR engine available")
            return ""
    
    def extract_text_from_scanned_pdf(self) -> Dict[str, Any]:
        """Extract text from scanned PDF page by page with memory optimization."""
        
        if self.ocr_engine is None:
            return {
                "text": "",
                "success": False,
                "extraction_method": "ocr_failed_no_engine",
                "warnings": self.warnings,
                "pages_processed": 0
            }
        
        doc = None
        try:
            doc = pymupdf.open(str(self.file_path))
            extracted_text = []
            pages_processed = 0
            failed_pages = 0
            total_pages = len(doc)
            
            # For large files, limit to first 50 pages to avoid memory exhaustion
            max_pages = min(total_pages, 50)
            if total_pages > 50:
                self.warnings.append(f"Large PDF ({total_pages} pages) - processing first 50 pages only to avoid memory exhaustion")
                print(f"[OCR] Large PDF ({total_pages} pages) - limiting to first {max_pages} pages")
            
            print(f"[OCR] Processing {max_pages}/{total_pages} pages with {self.ocr_engine}")
            
            for page_num in range(max_pages):
                try:
                    page = doc[page_num]
                    
                    # Render page to image with normal zoom (not 2x) to save memory
                    # For large files, use 1x zoom; for smaller files use 1.5x
                    zoom_factor = 1.0 if total_pages > 50 else 1.5
                    pix = page.get_pixmap(matrix=pymupdf.Matrix(zoom_factor, zoom_factor))
                    image_bytes = pix.tobytes()
                    
                    # Extract text via OCR
                    text = self._ocr_page(image_bytes)
                    
                    if text.strip():
                        extracted_text.append(text)
                        pages_processed += 1
                    else:
                        failed_pages += 1
                    
                    # Progress feedback
                    if (page_num + 1) % 10 == 0 or page_num == max_pages - 1:
                        print(f"[OCR] Processed {page_num + 1}/{max_pages} pages")
                
                except MemoryError:
                    self.warnings.append("Memory error during OCR processing - stopping")
                    print("[OCR] Memory error - stopping processing")
                    break
                except Exception as e:
                    self.warnings.append(f"OCR failed on page {page_num + 1}: {str(e)}")
                    failed_pages += 1
                    continue
            
            full_text = "\n\n".join(extracted_text)
            success = pages_processed > 0
            
            if failed_pages > 0:
                self.warnings.append(f"OCR failed on {failed_pages} pages")
            
            extraction_method = f"ocr_{self.ocr_engine}"
            if not success:
                extraction_method = f"ocr_{self.ocr_engine}_failed"
            
            return {
                "text": full_text,
                "success": success,
                "extraction_method": extraction_method,
                "warnings": self.warnings,
                "pages_processed": pages_processed,
                "pages_failed": failed_pages,
                "total_pages": total_pages
            }
        
        except Exception as e:
            self.warnings.append(f"Failed to process PDF: {str(e)}")
            return {
                "text": "",
                "success": False,
                "extraction_method": f"ocr_{self.ocr_engine}_error",
                "warnings": self.warnings,
                "pages_processed": 0
            }
        
        finally:
            if doc is not None:
                doc.close()


def extract_text_with_ocr(file_path: Path) -> Dict[str, Any]:
    """
    Main entry point for OCR extraction.
    
    Returns:
        Dict with:
        - text: Extracted text
        - success: Whether extraction succeeded
        - extraction_method: "ocr_rapidocr", "ocr_tesseract", etc.
        - warnings: Any warnings
        - pages_processed: Number of pages processed
    """
    processor = OCRProcessor(file_path)
    return processor.extract_text_from_scanned_pdf()


def is_scanned_pdf(text: str, min_chars: int = 100) -> bool:
    """
    Detect if a PDF is scanned (no text layer).
    
    A PDF is considered scanned if extracted text is too short
    (less than min_chars per page on average).
    """
    return len(text.strip()) < min_chars
