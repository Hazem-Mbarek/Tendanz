"""
Step 1: Parse PDF using Docling
Extracts text, element types, page numbers, and table structure.
Outputs doc_id (SHA-256 hash) and normalized document structure.
"""

import hashlib
import json
from pathlib import Path
from typing import Any

try:
    from docling.document_converter import DocumentConverter
except ImportError:
    raise ImportError("docling not installed. Install with: pip install docling")


def compute_doc_id(pdf_path: str) -> str:
    """Compute SHA-256 hash of PDF file as doc_id."""
    sha256_hash = hashlib.sha256()
    with open(pdf_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def extract_with_docling(pdf_path: str):
    """
    Use Docling to convert PDF to structured document.
    Returns Document object with parsed elements.
    """
    converter = DocumentConverter()
    doc = converter.convert(pdf_path)
    return doc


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
        "page": page_num,
    }
    
    # For tables, extract cell structure
    if hasattr(item, "data") and hasattr(item.data, "table_cells"):
        try:
            cells = []
            for cell_idx, cell in enumerate(item.data.table_cells):
                cell_obj = {
                    "cell_id": f"c{cell_idx}",
                    "row": getattr(cell, "start_row_offset_idx", 0),
                    "col": getattr(cell, "start_col_offset_idx", 0),
                    "row_span": getattr(cell, "row_span", 1),
                    "col_span": getattr(cell, "col_span", 1),
                    "text": str(getattr(cell, "text", "")),
                    "column_header": getattr(cell, "column_header", False),
                    "row_header": getattr(cell, "row_header", False),
                }
                cells.append(cell_obj)
            normalized["table_cells"] = cells
        except Exception:
            pass  # If table extraction fails, just keep text
    
    return normalized


def parse_pdf(pdf_path: str, product: str) -> dict:
    """
    Main parse function.
    Args:
        pdf_path: Path to PDF file
        product: Product type (auto, santé SR, santé SNR, MRH)
    
    Returns:
        dict with doc_id, source_file, product, and normalized elements
    """
    pdf_path = Path(pdf_path)
    if not pdf_path.exists():
        raise FileNotFoundError(f"PDF not found: {pdf_path}")
    
    doc_id = compute_doc_id(str(pdf_path))
    
    # Extract with Docling
    result = extract_with_docling(str(pdf_path))
    doc = result.document
    
    # Normalize elements by iterating all items with page numbers
    elements = []
    for item, page_num in doc.iterate_items():
        # Skip items with no text
        text = getattr(item, "text", "").strip()
        if not text:
            continue
        
        normalized = normalize_element(item, int(page_num))
        elements.append(normalized)
    
    parsed_doc = {
        "doc_id": doc_id,
        "source_file": pdf_path.name,
        "product": product,
        "total_pages": len(doc.pages),  # This is a dict keyed by page_no
        "elements": elements,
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
