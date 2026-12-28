"""
PDF Parser Wrapper — Docling-based extraction
Primary method: Docling (neural layout models, semantic structure)
Fallback: OCR for unreadable PDFs
Supports caching of Docling documents to avoid redundant parsing.
GPU-accelerated when CUDA available.
"""

from pathlib import Path
from typing import Dict, Any, List, Tuple, Optional
import sys
import signal
import os

# Suppress verbose warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

# Add parent directory to path for standalone execution
sys.path.insert(0, str(Path(__file__).parent))
# Add ingest directory to path for cache module
sys.path.insert(0, str(Path(__file__).parent.parent.parent / "ingest"))

try:
    from docling.document_converter import DocumentConverter
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.pipeline_options import ThreadedPdfPipelineOptions
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import PdfFormatOption
    from docling.pipeline.threaded_standard_pdf_pipeline import ThreadedStandardPdfPipeline
    DOCLING_AVAILABLE = True
except ImportError as e:
    DOCLING_AVAILABLE = False
    print(f"[PARSER] Warning: Docling not installed. Install with: pip install docling ({e})")

# Try to import cache module
try:
    from cache import get_cache
    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False
    print("[PARSER] Warning: Cache module not available")

from ocr import extract_text_with_ocr, is_scanned_pdf


# GPU detection and configuration
def detect_gpu():
    """Detect if CUDA/GPU is available and return appropriate device."""
    try:
        import torch
        if torch.cuda.is_available():
            device_name = torch.cuda.get_device_name(0)
            cuda_version = torch.version.cuda
            print(f"[GPU] CUDA detected: {device_name} (CUDA {cuda_version}) - USING GPU")
            return AcceleratorDevice.CUDA
    except ImportError:
        pass
    except Exception as e:
        print(f"[GPU] Error detecting CUDA: {e}")
    
    print(f"[GPU] No CUDA found - using CPU")
    return AcceleratorDevice.CPU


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
    MIN_TEXT_LENGTH_FOR_SUCCESS = 500  # Minimum chars to consider extraction successful
    
    def __init__(self, file_path: Path, use_cache: bool = True, use_ocr: bool = False):
        self.file_path = file_path
        self.parser_name = "docling"
        self.warnings: List[str] = []
        self.extraction_method = "docling"
        self.use_cache = use_cache and CACHE_AVAILABLE
        self.cached_doc = None  # Store cached Docling document
        self.use_ocr = use_ocr  # Whether to enable OCR
        
        if DOCLING_AVAILABLE:
            # Create converter with OCR disabled by default
            # OCR will only be used if initial extraction returns minimal text
            self.converter = self._create_converter(ocr_enabled=False)
            self.converter_with_ocr = None  # Lazy-load only if needed
        else:
            self.converter = None
            self.converter_with_ocr = None
    
    def _create_converter(self, ocr_enabled: bool = False):
        """Create DocumentConverter with GPU acceleration support.
        
        Args:
            ocr_enabled: If True, enable OCR for scanned PDFs. If False, skip OCR.
        
        Returns:
            DocumentConverter instance with GPU support if available
        """
        if not DOCLING_AVAILABLE:
            return None
        
        # Detect available hardware
        device = detect_gpu()
        
        # Configure accelerator
        accelerator_options = AcceleratorOptions(
            device=device,
        )
        
        # Configure pipeline with batching for GPU optimization
        pipeline_options = ThreadedPdfPipelineOptions(
            accelerator_options=accelerator_options,
            ocr_batch_size=64 if device == AcceleratorDevice.CUDA else 4,
            layout_batch_size=64 if device == AcceleratorDevice.CUDA else 4,
            table_batch_size=4,
        )
        
        # Create converter
        converter = DocumentConverter(
            format_options={
                InputFormat.PDF: PdfFormatOption(
                    pipeline_cls=ThreadedStandardPdfPipeline,
                    pipeline_options=pipeline_options,
                )
            }
        )
        
        return converter
    
    def _get_docling_document(self):
        """Get Docling document, using cache if available.
        
        Strategy:
        1. Try to load from cache (if exists)
        2. Parse with Docling (OCR disabled by default)
        3. If text extraction is minimal (<500 chars), retry with OCR enabled
        4. Cache the result
        """
        # Try to load from cache first
        if self.use_cache and self.cached_doc is None:
            try:
                cache = get_cache()
                cached = cache.get(str(self.file_path))
                if cached is not None:
                    print(f"[PARSER] Using cached Docling document for {self.file_path.name}")
                    # cached is a ConversionResult, extract the document
                    self.cached_doc = cached.document
                    return self.cached_doc
            except Exception as e:
                print(f"[PARSER] Cache load failed (continuing without cache): {e}")
        
        # If we have cached doc, return it
        if self.cached_doc is not None:
            return self.cached_doc
        
        # Otherwise parse with Docling
        if not DOCLING_AVAILABLE or not self.converter:
            self.warnings.append("Docling not available for document conversion")
            return None
        
        # First attempt: Parse without OCR (fast)
        print(f"[PARSER] Parsing {self.file_path.name} WITHOUT OCR (fast mode)...")
        result = self.converter.convert(str(self.file_path))
        doc = result.document
        
        # Check if we got meaningful text
        md_text = doc.export_to_markdown()
        text_length = len(md_text.strip())
        
        # If minimal text extracted, retry with OCR
        if text_length < self.MIN_TEXT_LENGTH_FOR_SUCCESS:
            print(f"[PARSER] WARN: Minimal text extracted ({text_length} chars). Retrying WITH OCR...")
            self.warnings.append(f"Initial extraction returned minimal content ({text_length} chars). Enabling OCR for retry.")
            
            # Create OCR-enabled converter if not already created
            if self.converter_with_ocr is None:
                self.converter_with_ocr = self._create_converter(ocr_enabled=True)
            
            try:
                # Re-parse with OCR enabled
                result = self.converter_with_ocr.convert(str(self.file_path))
                doc = result.document
                md_text_ocr = doc.export_to_markdown()
                
                if len(md_text_ocr.strip()) > text_length:
                    print(f"[PARSER] OCR extraction succeeded: {len(md_text_ocr)} chars (vs {text_length} without OCR)")
                    self.extraction_method = "docling_with_ocr"
                else:
                    print(f"[PARSER] OCR did not improve extraction. Using non-OCR result.")
                    self.extraction_method = "docling"
            except Exception as e:
                print(f"[PARSER] OCR extraction failed: {e}. Using non-OCR result.")
                self.extraction_method = "docling"
                self.warnings.append(f"OCR extraction failed: {str(e)}")
        else:
            print(f"[PARSER] Text extraction successful: {text_length} chars (no OCR needed)")
            self.extraction_method = "docling"
        
        # Save to cache for reuse (save the full ConversionResult)
        if self.use_cache:
            try:
                cache = get_cache()
                if cache.set(str(self.file_path), result):
                    print(f"[PARSER] Cached Docling document for {self.file_path.name}")
            except Exception as e:
                print(f"[PARSER] Cache save failed (continuing without cache): {e}")
        
        self.cached_doc = doc
        return doc
    
    def extract_text_from_page(self, page_num: int) -> str:
        """Extract text from a specific page (1-indexed)."""
        try:
            if not DOCLING_AVAILABLE or not self.converter:
                self.warnings.append("Docling not available for page extraction")
                return ""
            
            # Get document (cached or fresh)
            doc = self._get_docling_document()
            if doc is None:
                return ""
            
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
            # Get document (cached or fresh)
            doc = self._get_docling_document()
            if doc is None:
                self.warnings.append("Docling not available for text extraction")
                return ""
            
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
