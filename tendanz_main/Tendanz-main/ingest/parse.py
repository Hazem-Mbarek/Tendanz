"""
Step 1: Parse PDF using Docling
Extracts text, element types, page numbers, and table structure.
Outputs doc_id (SHA-256 hash) and normalized document structure.
Supports caching of Docling document to avoid redundant parsing.
"""

import hashlib
import json
import logging
import os
from pathlib import Path
from typing import Any

# Suppress verbose warnings from Docling, RapidOCR, TensorFlow
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'  # TensorFlow: 0=all, 1=info, 2=warning, 3=error
logging.getLogger("RapidOCR").setLevel(logging.ERROR)
logging.getLogger("docling").setLevel(logging.ERROR)
logging.getLogger("tensorflow").setLevel(logging.ERROR)
logging.getLogger("PIL").setLevel(logging.ERROR)

try:
    from docling.document_converter import DocumentConverter
    from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
    from docling.datamodel.pipeline_options import ThreadedPdfPipelineOptions
    from docling.datamodel.base_models import InputFormat
    from docling.document_converter import PdfFormatOption
    from docling.pipeline.threaded_standard_pdf_pipeline import ThreadedStandardPdfPipeline
except ImportError as e:
    raise ImportError(f"docling not installed. Install with: pip install docling ({e})")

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

# Try to import cache module
try:
    from cache import get_cache
    CACHE_AVAILABLE = True
except ImportError:
    CACHE_AVAILABLE = False
    print("[PARSE] Warning: Cache module not available")


def compute_doc_id(pdf_path: str) -> str:
    """Compute SHA-256 hash of PDF file as doc_id."""
    sha256_hash = hashlib.sha256()
    with open(pdf_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def _create_converter(ocr_enabled: bool = False):
    """
    Create DocumentConverter with optional GPU acceleration.
    
    Args:
        ocr_enabled: If True, enable OCR (slower, for scanned PDFs)
                    If False, use fast direct text extraction (no OCR)
    
    Returns:
        DocumentConverter configured for optimal performance
    """
    # Detect available hardware
    device = detect_gpu()
    
    # Configure accelerator
    accelerator_options = AcceleratorOptions(
        device=device,
    )
    
    # Configure pipeline with batching for GPU optimization
    pipeline_options = ThreadedPdfPipelineOptions(
        accelerator_options=accelerator_options,
        layout_batch_size=64 if device == AcceleratorDevice.CUDA else 4,
        table_batch_size=4,
    )
    
    # Choose pipeline based on ocr_enabled flag
    if ocr_enabled:
        # With OCR: Use ThreadedStandardPdfPipeline (slower but handles scanned PDFs)
        from docling.pipeline.threaded_standard_pdf_pipeline import ThreadedStandardPdfPipeline as OCRPipeline
        # Note: ocr_batch_size=64 causes GPU OOM on large PDFs (79+ pages) with GTX 1650
        # Using batch_size=4 for stability across all PDF sizes
        pipeline_options.ocr_batch_size = 4
        pipeline_cls = OCRPipeline
        pipeline_name = "ThreadedStandardPdfPipeline (with OCR)"
    else:
        # Without OCR: Use StandardPdfPipeline (fast, direct text extraction only)
        from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline as FastPipeline
        pipeline_cls = FastPipeline
        pipeline_name = "StandardPdfPipeline (no OCR)"
    
    # Create converter
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_cls=pipeline_cls,
                pipeline_options=pipeline_options,
            )
        }
    )
    
    return converter, pipeline_name


def extract_pdf_page_range(pdf_path: str, start_page: int, end_page: int, ocr_enabled: bool = False):
    """
    Extract a specific page range from PDF to conserve GPU memory on large files.
    Uses PyPDF2 to split PDF into ranges, then processes each range separately.
    
    Args:
        pdf_path: Path to PDF file
        start_page: Starting page (1-indexed)
        end_page: Ending page (1-indexed, inclusive)
        ocr_enabled: If True, enable OCR
        
    Returns:
        Extracted document from page range
    """
    try:
        from PyPDF2 import PdfReader, PdfWriter
    except ImportError:
        raise ImportError("PyPDF2 not installed. Install with: pip install PyPDF2")
    
    import tempfile
    import os
    
    # Read PDF and extract page range
    reader = PdfReader(pdf_path)
    writer = PdfWriter()
    
    # Clamp to actual page count
    total_pages = len(reader.pages)
    start_page = max(1, min(start_page, total_pages))
    end_page = max(start_page, min(end_page, total_pages))
    
    # Add pages to writer (pages are 0-indexed in PyPDF2)
    for page_num in range(start_page - 1, end_page):
        writer.add_page(reader.pages[page_num])
    
    # Write to temporary file
    temp_pdf = tempfile.NamedTemporaryFile(suffix='.pdf', delete=False)
    try:
        with open(temp_pdf.name, 'wb') as f:
            writer.write(f)
        
        # Extract the range using Docling
        result = extract_with_docling(temp_pdf.name, ocr_enabled=ocr_enabled)
        return result
    finally:
        # Clean up temp file
        try:
            os.unlink(temp_pdf.name)
        except:
            pass


def extract_with_docling(pdf_path: str, ocr_enabled: bool = False):
    """
    Use Docling to convert PDF to structured document.
    Uses cache if available to avoid redundant parsing.
    Returns ConversionResult object (has .document property).
    """
    import sys
    from io import StringIO
    
    # Try to load from cache first
    if CACHE_AVAILABLE:
        try:
            cache = get_cache()
            # Cache key includes OCR setting to distinguish modes
            cache_key = f"{str(pdf_path)}_ocr{ocr_enabled}"
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                print(f"      [+] Loaded from cache (skipped parsing)")
                return cached_result
        except Exception as e:
            print(f"      [!] Cache unavailable: {str(e)[:60]}...")
    
    # Parse with Docling (slow operation) - suppress RapidOCR stderr
    ocr_status = "with OCR" if ocr_enabled else "no-OCR"
    print(f"      >> Parsing with Docling ({ocr_status})...")
    
    # Temporarily suppress stderr for Docling/RapidOCR warnings
    old_stderr = sys.stderr
    sys.stderr = StringIO()
    try:
        converter, pipeline_name = _create_converter(ocr_enabled=ocr_enabled)
        result = converter.convert(pdf_path)
        print(f"      >> Pipeline: {pipeline_name}")
    finally:
        sys.stderr = old_stderr
    
    # Save to cache for reuse by chunking (cache the full result)
    if CACHE_AVAILABLE:
        try:
            cache = get_cache()
            # Cache key includes OCR setting to distinguish modes
            cache_key = f"{str(pdf_path)}_ocr{ocr_enabled}"
            if cache.set(cache_key, result):
                print(f"      [+] Cached for reuse")
        except Exception as e:
            print(f"      [!] Cache save failed: {str(e)[:60]}...")
    
    return result


def normalize_element(item: Any, page_num: int) -> dict:
    """
    Normalize a Docling item to our schema.
    Preserves: type, text, page_number, table structure.
    """
    # Get label (item type) from the item
    label = getattr(item, "label", None)
    elem_type = str(label) if label else "unknown"
    text = getattr(item, "text", "").strip()
    
    normalized = {
        "type": elem_type,
        "text": text,
        "page": page_num,  # Can be None if prov missing
    }
    
    # For tables, extract cell structure
    if hasattr(item, "data") and hasattr(item.data, "table_cells"):
        try:
            cells = []
            table_cells = item.data.table_cells
            if table_cells:
                # First pass: determine grid dimensions
                max_row = 0
                max_col = 0
                for docling_cell in table_cells:
                    if hasattr(docling_cell, 'end_row_offset_idx'):
                        max_row = max(max_row, docling_cell.end_row_offset_idx)
                    if hasattr(docling_cell, 'end_col_offset_idx'):
                        max_col = max(max_col, docling_cell.end_col_offset_idx)
                
                num_rows = max_row
                num_cols = max_col
                
                # Second pass: convert cells to normalized format
                cell_map = {}
                for cell_idx, docling_cell in enumerate(table_cells):
                    cell_id = f"c{cell_idx}"
                    cell_obj = {
                        "cell_id": cell_id,
                        "row": getattr(docling_cell, "start_row_offset_idx", 0),
                        "col": getattr(docling_cell, "start_col_offset_idx", 0),
                        "row_span": getattr(docling_cell, "row_span", 1),
                        "col_span": getattr(docling_cell, "col_span", 1),
                        "text": str(getattr(docling_cell, "text", "")),
                        "column_header": getattr(docling_cell, "column_header", False),
                        "row_header": getattr(docling_cell, "row_header", False),
                        "row_section": getattr(docling_cell, "row_section", False),
                    }
                    cells.append(cell_obj)
                    
                    # Mark all positions this cell occupies
                    start_row = cell_obj["row"]
                    start_col = cell_obj["col"]
                    for r in range(start_row, start_row + cell_obj["row_span"]):
                        for c in range(start_col, start_col + cell_obj["col_span"]):
                            cell_map[(r, c)] = cell_id
                
                # Store normalized table data
                normalized["table_cells"] = cells
                normalized["table_rows"] = num_rows
                normalized["table_cols"] = num_cols
        except Exception:
            pass  # If table extraction fails, just keep text
    
    return normalized


def parse_pdf(pdf_path: str, product: str, use_cache: bool = True, ocr_enabled: bool = False) -> dict:
    """
    Main parse function.
    Args:
        pdf_path: Path to PDF file
        product: Product type (auto, santé SR, santé SNR, MRH)
        use_cache: If True, load pre-parsed Docling document from cache (skips re-parsing)
        ocr_enabled: If True, enable OCR for scanned PDFs (slower)
    
    Returns:
        dict with doc_id, source_file, product, and normalized elements
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    
    doc_id = compute_doc_id(str(pdf_path))
    
    # Try to load cached Docling document first (if extraction already ran)
    doc = None
    if use_cache and CACHE_AVAILABLE:
        try:
            cache = get_cache()
            # Cache key includes OCR setting to distinguish modes
            cache_key = f"{str(pdf_path)}_ocr{ocr_enabled}"
            cached_result = cache.get(cache_key)
            if cached_result is not None:
                # Cached result is a ConversionResult, extract document
                doc = cached_result.document if hasattr(cached_result, 'document') else cached_result
                print(f"      [+] Using cached document (re-parsing skipped)")
        except Exception as e:
            pass  # Continue with fresh parsing
    
    # If not cached, extract with Docling
    if doc is None:
        result = extract_with_docling(str(pdf_path), ocr_enabled=ocr_enabled)
        doc = result.document
    
    # Normalize elements by iterating all items with page numbers
    # Note: iterate_items() returns (item, level), not (item, page_no)
    # Page number comes from item.prov[0].page_no
    elements = []
    table_count = 0
    for item, level in doc.iterate_items():
        # Check if this is a table
        label = getattr(item, "label", None)
        elem_type = str(label) if label else "unknown"
        if elem_type == "table":
            table_count += 1
        
        # Skip items with no text AND no table structure
        text = getattr(item, "text", "").strip()
        has_table = hasattr(item, "data") and hasattr(item.data, "table_cells")
        
        if not text and not has_table:
            continue
        
        # Extract page number from provenance
        page_num = None
        if hasattr(item, "prov") and item.prov:
            page_num = int(item.prov[0].page_no)
        
        normalized = normalize_element(item, page_num)
        elements.append(normalized)
    
    parsed_doc = {
        "doc_id": doc_id,
        "source_file": pdf_path.name,
        "product": product,
        "total_pages": len(doc.pages),  # This is a dict keyed by page_no
        "elements": elements,
        "table_count_parsed": table_count,
    }
    
    return parsed_doc


def save_parsed(parsed_doc: dict, output_dir: str) -> str:
    """Save parsed document to JSONL for inspection."""
    output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_file = output_dir / f"{parsed_doc['doc_id']}.jsonl"
    with open(output_file, "w", encoding="utf-8") as f:
        for elem in parsed_doc["elements"]:
            f.write(json.dumps(elem, ensure_ascii=False) + "\n")
    
    # Also save metadata
    meta_file = output_dir / f"{parsed_doc['doc_id']}_meta.json"
    with open(meta_file, "w", encoding="utf-8") as f:
        json.dump({
            "doc_id": parsed_doc["doc_id"],
            "source_file": parsed_doc["source_file"],
            "product": parsed_doc["product"],
            "total_pages": parsed_doc["total_pages"],
            "total_elements": len(parsed_doc["elements"]),
        }, f, ensure_ascii=False, indent=2)
    
    return str(output_file)


if __name__ == "__main__":
    # Example usage
    import sys
    
    if len(sys.argv) < 3:
        print("Usage: python parse.py <pdf_path> <product>")
        print("Example: python parse.py data/knowledge/CG3auto.pdf auto")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    product = sys.argv[2]
    
    print(f"Parsing {pdf_path} (product: {product})...")
    parsed = parse_pdf(pdf_path, product)
    
    output_file = save_parsed(parsed, "data/parsed")
    print(f"Saved to {output_file}")
    print(f"Doc ID: {parsed['doc_id']}")
    print(f"Total elements: {len(parsed['elements'])}")
