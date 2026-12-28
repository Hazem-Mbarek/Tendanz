"""
Run PDF extraction in page ranges to conserve GPU memory on large PDFs.
Splits PDF into chunks (default 20 pages per range) and processes separately,
then merges results back together.
"""

import sys
import os
import json
from pathlib import Path
from PyPDF2 import PdfReader, PdfWriter
from parse import extract_with_docling, compute_doc_id
from structure import structure_parsed_doc
from chunk_hierarchical import create_hierarchical_chunks
from group import group_chunks
from postprocess import postprocess_chunks
from pdf_stripper import PDFStripper
import tempfile
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def get_pdf_page_count(pdf_path: str) -> int:
    """Get total page count of PDF."""
    try:
        reader = PdfReader(pdf_path)
        return len(reader.pages)
    except Exception as e:
        logger.error(f"Failed to get page count: {e}")
        return 0


def extract_pdf_pages_range(pdf_path: str, start_page: int, end_page: int, ocr_enabled: bool = False):
    """Extract a specific page range and return as Docling document."""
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


def run_pipeline_by_ranges(pdf_path: str, product: str, pages_per_range: int = 20):
    """
    Full pipeline with memory-efficient page-range extraction.
    """
    pdf_path = Path(pdf_path).resolve()
    
    if not pdf_path.exists():
        print(f"[ERROR] File not found: {pdf_path}")
        return
    
    print("=" * 80)
    print(f"PDF: {pdf_path.name}")
    print(f"Product: {product}")
    print(f"Page range size: {pages_per_range} pages")
    print("=" * 80)
    
    # Step 0: Strip PDF
    print("[STEP 0] Strip PDF")
    stripper = PDFStripper(str(pdf_path))
    stripped_pdf, strip_report = stripper.strip_and_save()
    removed_count = sum(1 for v in strip_report.values() if v)
    print(f"  [+] Non-page content removed: {removed_count}")
    
    # Step 1: Extract by page ranges
    print("[STEP 1] Parse PDF (by page ranges)")
    total_pages = get_pdf_page_count(str(stripped_pdf))
    doc_id = compute_doc_id(str(pdf_path))
    ocr_enabled = True  # Using OCR mode
    
    # Collect all documents from ranges
    all_docs = []
    
    for start_page in range(1, total_pages + 1, pages_per_range):
        end_page = min(start_page + pages_per_range - 1, total_pages)
        print(f"  Extracting pages {start_page}-{end_page}...")
        
        try:
            result = extract_pdf_pages_range(
                str(stripped_pdf),
                start_page=start_page,
                end_page=end_page,
                ocr_enabled=ocr_enabled
            )
            if result and hasattr(result, 'document') and result.document:
                all_docs.append(result.document)
                print(f"    [+] Extracted {start_page}-{end_page}")
        except Exception as e:
            print(f"    [!] Failed: {str(e)[:60]}")
    
    if not all_docs:
        print(f"  [ERROR] No documents extracted")
        return
    
    print(f"  [+] Documents extracted: {len(all_docs)}")
    print(f"  [+] Doc ID: {doc_id[:16]}...")
    print(f"  [+] Pages: {total_pages}")
    
    # Step 2: Build structure on first document
    print("[STEP 2] Build Structure")
    parsed_doc = structure_parsed_doc(all_docs[0])
    print(f"  [+] Elements with structure: {len(parsed_doc['elements'])}")
    
    # Step 3: Create chunks
    print("[STEP 3] Create Chunks")
    hierarchical_chunks = create_hierarchical_chunks(parsed_doc["elements"])
    print(f"  [+] Hierarchical chunks: {len(hierarchical_chunks)}")
    
    # Step 4: Merge similar
    print("[STEP 4] Merge Similar")
    merged_chunks = group_chunks(hierarchical_chunks)
    print(f"  [+] Chunks after merge: {len(merged_chunks)}")
    print(f"  [!] {len(hierarchical_chunks) - len(merged_chunks)} chunks merged")
    
    # Step 5: Post-process
    print("[STEP 5] Post-Process")
    final_chunks = postprocess_chunks(merged_chunks, doc_id, str(pdf_path), product)
    print(f"  [+] Final chunks: {len(final_chunks)}")
    
    # Save output
    output_dir = Path("../data/chunks")
    output_dir.mkdir(parents=True, exist_ok=True)
    
    output_file = output_dir / f"{pdf_path.stem}_chunks.jsonl"
    with open(output_file, 'w', encoding='utf-8') as f:
        for chunk in final_chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
    
    print(f"\n>>> Complete -> {len(final_chunks)} chunks ready")
    print(f"[+] Saved: {output_file}")
    
    return final_chunks


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_pdf_by_ranges.py <pdf_path> <product> [pages_per_range]")
        print("  Example: python run_pdf_by_ranges.py ../data/knowledge/files/CG4MRH.pdf MRH 20")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    product = sys.argv[2] if len(sys.argv) > 2 else "unknown"
    pages_per_range = int(sys.argv[3]) if len(sys.argv) > 3 else 20
    
    run_pipeline_by_ranges(pdf_path, product, pages_per_range)
