#!/usr/bin/env python3
"""
Test script for PDF ingestion pipeline.
Tests basic validation, extraction, and classification.
"""

import sys
from pathlib import Path
import os

# Set UTF-8 encoding for output
os.environ['PYTHONIOENCODING'] = 'utf-8'

# Add backend to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

from pdf_ingestion import process_pdf

def main():
    print("\n" + "="*70)
    print("PDF INGESTION PIPELINE - FUNCTIONAL TEST")
    print("="*70)
    
    # Look for any PDF file we can test with
    base_dir = Path(__file__).parent.parent / "data"
    
    test_file = None
    for pdf_path in base_dir.rglob("*.pdf"):
        if pdf_path.stat().st_size > 10000:  # At least 10KB
            test_file = pdf_path
            break
    
    if not test_file:
        print("No test PDF files found. Creating a minimal test...")
        print("\nTo test, place PDF files in the data/knowledge/ folder")
        return
    
    print(f"\nTesting with: {test_file.name}")
    print(f"   File size: {test_file.stat().st_size / 1024:.1f} KB")
    
    # Process PDF
    success, result, output_file = process_pdf(str(test_file))
    
    if success:
        print(f"\n{'='*70}")
        print("SUCCESS - PIPELINE EXECUTION COMPLETED")
        print(f"{'='*70}")
        
        print(f"\nRESULTS SUMMARY:")
        print(f"  File ID: {result['file']['file_id']}")
        print(f"  Pages: {result['file']['page_count']}")
        print(f"  SHA256: {result['file']['sha256'][:16]}...")
        
        if result['documents']:
            doc = result['documents'][0]
            print(f"\nDOCUMENT {doc['document_id']}:")
            print(f"  Language: {doc.get('language', 'unknown')}")
            print(f"  Category: {doc.get('category', {}).get('value', 'unknown')} ({doc.get('category', {}).get('confidence', 'unknown')})")
            print(f"  Document Type: {doc.get('document_type', {}).get('value', 'unknown')} ({doc.get('document_type', {}).get('confidence', 'unknown')})")
            print(f"  Coverage: {doc.get('coverage_completeness', 'unknown')}")
            print(f"  Text Length: {doc['text_length']} characters")
            
            if doc.get('raw_text'):
                print(f"\nSAMPLE TEXT:")
                print(f"  {doc['raw_text'][:200]}...")
        
        if result['warnings']:
            print(f"\nWARNINGS ({len(result['warnings'])}):")
            for w in result['warnings'][:3]:
                print(f"  - {w}")
        
        print(f"\nOutput saved to: {output_file}")
        
    else:
        print(f"\n{'='*70}")
        print("FAILED - PIPELINE EXECUTION FAILED")
        print(f"{'='*70}")
        print(f"Error: {result.get('error', 'Unknown error')}")
        if result['warnings']:
            print(f"\nWarnings:")
            for w in result['warnings']:
                print(f"  - {w}")

if __name__ == "__main__":
    main()
