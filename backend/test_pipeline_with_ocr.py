"""
Test full pipeline with OCR fallback on scanned PDF
"""

import json
import sys
from pathlib import Path
from src.pdf_ingestion.pipeline import process_pdf

# Test on the scanned PDF
test_pdf = Path(__file__).parent.parent / "data/knowledge/files"
files = list(test_pdf.glob("*no_ocr*.pdf"))

if not files:
    print("ERROR: Could not find scanned PDF")
    sys.exit(1)

test_pdf = files[0]

print(f"\n{'='*70}")
print("PIPELINE TEST - Scanned PDF with OCR Fallback")
print(f"{'='*70}")
print(f"File: {test_pdf.name}")
print(f"File size: {test_pdf.stat().st_size / 1024 / 1024:.2f} MB")
print()

success, result, output_path = process_pdf(str(test_pdf))

if not success:
    print(f"FAILED: {result.get('error', 'Unknown error')}")
    sys.exit(1)

print(f"\n{'='*70}")
print("EXTRACTION RESULTS")
print(f"{'='*70}\n")

if result['documents']:
    doc = result['documents'][0]
    print(f"Status: SUCCESS (with OCR fallback)")
    print(f"Output file: {output_path}")
    print()
    print(f"Extraction Details:")
    print(f"  Text length: {doc.get('text_length', 0)} characters")
    print(f"  Language: {doc.get('language', 'unknown')}")
    print(f"  Category: {doc.get('category', {}).get('value', 'unknown')}")
    print(f"  Document type: {doc.get('document_type', {}).get('value', 'unknown')}")
    print(f"  Coverage: {doc.get('coverage_completeness', 'unknown')}")
    print(f"  Headings: {len(doc.get('headings', []))}")
    print(f"  Tables: {len(doc.get('tables', []))}")
    print()
    
    # Show extraction method
    processing = result.get('processing', {})
    print(f"Extraction Method:")
    print(f"  Parser: {processing.get('parser', 'unknown')}")
    print(f"  Method: {processing.get('extraction_method', 'unknown')}")
    print()
    
    # Compare to expected (from ground truth)
    expected_text = 41799  # From ground truth for CG2SR
    actual_text = doc.get('text_length', 0)
    if actual_text > 0:
        accuracy = (actual_text / expected_text) * 100
        print(f"Accuracy vs ground truth:")
        print(f"  Expected: {expected_text} chars")
        print(f"  Extracted: {actual_text} chars")
        print(f"  Accuracy: {accuracy:.1f}%")
        print()
        if accuracy > 90:
            print("RESULT: OCR Successfully extracted text from scanned PDF!")
        else:
            print(f"RESULT: OCR extracted {accuracy:.1f}% (may need refinement)")
    
    # Show sample
    text_lines = doc.get('raw_text', '').split('\n')[:5]
    print(f"Sample extracted text:")
    for line in text_lines:
        if line.strip():
            print(f"  {line[:70]}")

print()
