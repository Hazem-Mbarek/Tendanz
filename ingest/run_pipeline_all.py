#!/usr/bin/env python3
"""
Run full pipeline on all 4 PDFs with detailed logging
"""
import subprocess
import sys
from pathlib import Path

pdfs = [
    ("data/knowledge/CG1SNR.pdf", "santé SNR"),
    ("data/knowledge/CG2SR.pdf", "santé SR"),
    ("data/knowledge/CG3auto.pdf", "auto"),
    ("data/knowledge/CG4MRH.pdf", "MRH"),
]

print("=" * 80)
print("FULL PIPELINE: ALL 4 PDFs")
print("=" * 80)
print()

results = []

for pdf_path, product in pdfs:
    pdf_name = Path(pdf_path).name
    print(f"\n{'='*80}")
    print(f"Processing: {pdf_name} ({product})")
    print(f"{'='*80}\n")
    
    try:
        # Run pipeline with timeout
        result = subprocess.run(
            [sys.executable, "ingest/run_full_pipeline.py", pdf_path],
            cwd=Path(__file__).parent.parent,
            capture_output=False,
            timeout=600,  # 10 minutes per PDF
            text=True
        )
        
        results.append({
            "file": pdf_name,
            "product": product,
            "status": "OK" if result.returncode == 0 else "FAILED"
        })
        
    except subprocess.TimeoutExpired:
        print(f"\nERROR: {pdf_name} timed out after 600 seconds")
        results.append({
            "file": pdf_name,
            "product": product,
            "status": "TIMEOUT"
        })
    except Exception as e:
        print(f"\nERROR: {pdf_name} - {str(e)}")
        results.append({
            "file": pdf_name,
            "product": product,
            "status": "ERROR"
        })

# Summary
print()
print("=" * 80)
print("SUMMARY")
print("=" * 80)
for r in results:
    print(f"{r['file']:20} {r['product']:15} {r['status']}")
print("=" * 80)
