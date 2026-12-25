"""
Test OCR extraction on scanned PDF
"""

import sys
from pathlib import Path
from src.pdf_ingestion.ocr import extract_text_with_ocr

# Test on the scanned PDF
test_pdf = Path(__file__).parent.parent / "data/knowledge/files/1798060581948-CG2SR_no_ocr.pdf"

# Find the actual file
if not test_pdf.exists():
    files = list(Path(__file__).parent.parent.glob("data/knowledge/files/*no_ocr*.pdf"))
    if files:
        test_pdf = files[0]
    else:
        print("ERROR: Could not find scanned PDF")
        sys.exit(1)

print(f"\n{'='*70}")
print("OCR TEST - Scanned PDF Extraction")
print(f"{'='*70}")
print(f"File: {test_pdf.name}")
print(f"File size: {test_pdf.stat().st_size / 1024 / 1024:.2f} MB")
print()

result = extract_text_with_ocr(test_pdf)

print(f"\nRESULTS:")
print(f"  Success: {result['success']}")
print(f"  Extraction method: {result['extraction_method']}")
print(f"  Pages processed: {result.get('pages_processed', 0)}")
print(f"  Pages failed: {result.get('pages_failed', 0)}")
print(f"  Total pages: {result.get('total_pages', 0)}")
print(f"  Text extracted: {len(result['text'])} characters")
print(f"  Warnings: {len(result['warnings'])}")

if result['warnings']:
    print(f"\nWarnings:")
    for warning in result['warnings']:
        print(f"  - {warning}")

# Show sample of extracted text
if result['text']:
    lines = result['text'].split('\n')[:10]
    print(f"\nSample (first 10 lines):")
    for line in lines:
        if line.strip():
            print(f"  {line[:70]}")
else:
    print(f"\nNo text extracted")

print()
