"""
Batch run pipeline on all PDFs in data/knowledge/files
Saves outputs with proper file names
"""

import sys
import subprocess
from pathlib import Path
import json
import time
from datetime import datetime

# PDF to product mapping
PDF_MAPPING = {
    "CG1SNR.pdf": "santé SNR",
    "CG2SR.pdf": "santé SR",
    "CG3auto.pdf": "auto",
    "CG4MRH.pdf": "MRH",
}

def run_pdf(pdf_name: str, product: str):
    """Run pipeline on single PDF"""
    pdf_path = Path("../data/knowledge/files") / pdf_name
    
    if not pdf_path.exists():
        print(f"[SKIP] {pdf_name} not found")
        return None
    
    print(f"\n{'='*80}")
    print(f"[{datetime.now().strftime('%H:%M:%S')}] Processing: {pdf_name} ({product})")
    print(f"{'='*80}")
    
    try:
        result = subprocess.run(
            ["python", "run_single_pdf.py", str(pdf_path), product],
            capture_output=False,
            timeout=600
        )
        
        if result.returncode == 0:
            print(f"✓ {pdf_name} completed successfully")
            return True
        else:
            print(f"✗ {pdf_name} failed with code {result.returncode}")
            return False
            
    except subprocess.TimeoutExpired:
        print(f"✗ {pdf_name} timeout (exceeded 10 minutes)")
        return False
    except Exception as e:
        print(f"✗ {pdf_name} error: {e}")
        return False


def verify_outputs():
    """Verify all output files were created"""
    print(f"\n{'='*80}")
    print("VERIFICATION: Checking output files")
    print(f"{'='*80}\n")
    
    chunks_dir = Path("../data/chunks")
    extraction_dir = Path("../backend/pdf_extraction_output")
    
    results = {}
    
    for pdf_name in PDF_MAPPING.keys():
        pdf_stem = pdf_name.replace(".pdf", "")
        
        chunks_file = chunks_dir / f"{pdf_stem}_chunks.jsonl"
        extraction_file = extraction_dir / f"*{pdf_stem}*_extraction.json"
        
        chunks_exists = chunks_file.exists()
        extraction_exists = any(extraction_dir.glob(f"*{pdf_stem}*_extraction.json"))
        
        # Count chunks
        chunk_count = 0
        if chunks_exists:
            with open(chunks_file, 'r', encoding='utf-8') as f:
                chunk_count = sum(1 for _ in f)
        
        results[pdf_name] = {
            "chunks_file": chunks_file.name if chunks_exists else "MISSING",
            "chunks_count": chunk_count,
            "extraction_file": "EXISTS" if extraction_exists else "MISSING",
        }
        
        status = "✓" if (chunks_exists and extraction_exists) else "✗"
        print(f"{status} {pdf_name}")
        print(f"   Chunks: {chunks_file.name} ({chunk_count} chunks)")
        print(f"   Extraction: {'EXISTS' if extraction_exists else 'MISSING'}")
    
    return results


def main():
    print(f"\n{'='*80}")
    print("BATCH PDF PROCESSING")
    print(f"{'='*80}\n")
    
    print("PDFs to process:")
    for pdf_name, product in PDF_MAPPING.items():
        print(f"  - {pdf_name} ({product})")
    
    # Run all PDFs
    start_time = time.time()
    results = {}
    
    for pdf_name, product in PDF_MAPPING.items():
        success = run_pdf(pdf_name, product)
        results[pdf_name] = success
        time.sleep(1)  # Brief pause between PDFs
    
    elapsed = time.time() - start_time
    
    # Verify outputs
    output_verification = verify_outputs()
    
    # Summary
    print(f"\n{'='*80}")
    print("SUMMARY")
    print(f"{'='*80}\n")
    
    success_count = sum(1 for v in results.values() if v)
    total_count = len(results)
    
    print(f"Processed: {success_count}/{total_count} PDFs")
    print(f"Time: {elapsed/60:.1f} minutes\n")
    
    for pdf_name, success in results.items():
        status = "✓ PASS" if success else "✗ FAIL"
        print(f"{status}: {pdf_name}")
    
    print(f"\nOutput Locations:")
    print(f"  Chunks: data/chunks/")
    print(f"  Extraction: backend/pdf_extraction_output/")
    print(f"  Threats: data/threats/")
    
    print(f"\n{'='*80}")


if __name__ == "__main__":
    main()
