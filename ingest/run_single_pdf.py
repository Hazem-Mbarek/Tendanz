"""
Run pipeline on a single PDF.
Used by TypeScript backend to chunk uploaded file.
"""

import sys
import os
from pathlib import Path

# Get PDF path from command line
if len(sys.argv) < 2:
    print("Usage: python run_single_pdf.py <pdf_path> [product_type]")
    sys.exit(1)

pdf_path = sys.argv[1]
product_type = sys.argv[2] if len(sys.argv) > 2 else "unknown"

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

# Suppress verbose logging
import logging
logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('tensorflow').setLevel(logging.ERROR)

from pipeline import IngestPipeline


def main():
    # Initialize pipeline
    base_dir = Path(__file__).parent.parent
    extraction_dir = base_dir / "backend" / "pdf_extraction_output"
    chunks_dir = base_dir / "data" / "chunks"
    threats_dir = base_dir / "data" / "threats"
    
    pipeline = IngestPipeline(
        output_base=str(base_dir / "data"),
        extraction_output_dir=str(extraction_dir),
        chunks_output_dir=str(chunks_dir),
        threats_output_dir=str(threats_dir),
    )
    
    pdf_name = Path(pdf_path).name
    print("=" * 80)
    print(f"RUNNING CHUNKING PIPELINE ON: {pdf_name}")
    print("=" * 80)
    print()
    
    try:
        chunks, doc_id = pipeline.ingest(pdf_path, product_type)
        
        # Statistics
        tokens = sorted([c.get("token_count", 0) for c in chunks])
        types = {}
        for c in chunks:
            t = c.get("type", "unknown")
            types[t] = types.get(t, 0) + 1
        
        pages_set = set()
        for c in chunks:
            pages_set.add(c.get("page_start", 0))
        
        print()
        print("=" * 80)
        print("RESULT")
        print("=" * 80)
        print(f"Chunks: {len(chunks)}")
        print(f"Types: {types}")
        print(f"Pages: {min(pages_set) if pages_set else 0}-{max(pages_set) if pages_set else 0}")
        print(f"Max tokens: {max(tokens) if tokens else 0}")
        print(f"Doc ID: {doc_id}")
        print()
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
