"""
Run full pipeline on all 4 PDFs.
Save chunks with both doc_id and filename.
"""

import os
import sys
from pathlib import Path

os.chdir(Path(__file__).parent)
sys.path.insert(0, str(Path(__file__).parent))

# Suppress verbose logging
import logging
logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('tensorflow').setLevel(logging.ERROR)

from pipeline import IngestPipeline

def main():
    pipeline = IngestPipeline(output_base="../data")
    
    pdfs = [
        ("../data/knowledge/CG1SNR.pdf", "santé SNR"),
        ("../data/knowledge/CG2SR.pdf", "santé SR"),
        ("../data/knowledge/CG3auto.pdf", "auto"),
        ("../data/knowledge/CG4MRH.pdf", "MRH"),
    ]
    
    print("=" * 80)
    print("RUNNING FULL PIPELINE ON ALL 4 PDFs")
    print("=" * 80)
    print()
    
    results = []
    
    for pdf_path, product in pdfs:
        pdf_name = Path(pdf_path).name
        print(f"\nProcessing: {pdf_name} ({product})")
        print("-" * 80)
        
        try:
            chunks, doc_id = pipeline.ingest(pdf_path, product)
            
            # Statistics
            tokens = sorted([c.get("token_count", 0) for c in chunks])
            types = {}
            for c in chunks:
                t = c.get("type", "unknown")
                types[t] = types.get(t, 0) + 1
            
            pages = set(c.get("page_start") for c in chunks)
            max_page = max(pages) if pages else 0
            
            results.append({
                "file": pdf_name,
                "product": product,
                "chunks": len(chunks),
                "types": types,
                "max_page": max_page,
                "max_tokens": max(tokens) if tokens else 0,
            })
            
            print(f"  Chunks: {len(chunks)}")
            print(f"  Types: {types}")
            print(f"  Pages: 1-{max_page}")
            print(f"  Max tokens: {max(tokens) if tokens else 0}")
            print(f"  Doc ID: {doc_id}")
            
        except Exception as e:
            print(f"  ERROR: {e}")
            import traceback
            traceback.print_exc()
    
    # Summary
    print()
    print("=" * 80)
    print("SUMMARY")
    print("=" * 80)
    for r in results:
        print(f"{r['file']:20} {r['chunks']:5} chunks  pages: 1-{r['max_page']:2}  max tokens: {r['max_tokens']:4}")

if __name__ == "__main__":
    main()
