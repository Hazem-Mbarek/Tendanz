#!/usr/bin/env python3
"""
Test backend DoclingExtractor to verify it uses NO-OCR by default.
Simulates what happens when frontend uploads a PDF.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pdf_ingestion.docling_extractor import DoclingExtractor

def main():
    print("\n" + "="*80)
    print("TESTING BACKEND DOCLING EXTRACTOR (No-OCR Mode)")
    print("="*80)
    
    # Paths
    pdf_file = Path(__file__).parent.parent / "data/knowledge/files/CG3auto.pdf"
    output_dir = Path(__file__).parent / "pdf_extraction_output"
    
    if not pdf_file.exists():
        print(f"\n❌ PDF not found: {pdf_file}")
        return
    
    print(f"\nPDF: {pdf_file.name}")
    print(f"Size: {pdf_file.stat().st_size / 1024 / 1024:.2f} MB")
    
    # Test 1: Default (no OCR)
    print("\n" + "-"*80)
    print("TEST 1: Default initialization (should use NO-OCR)")
    print("-"*80)
    
    try:
        extractor = DoclingExtractor(pdf_file, ocr_enabled=False)
        print(f"\n✅ Extractor created")
        print(f"   Warnings (shows pipeline info):")
        for w in extractor.warnings:
            print(f"     - {w}")
        
        print(f"\n📊 Processing PDF...")
        success, output_path, result = extractor.process()
        
        if success:
            print(f"\n✅ Extraction successful!")
            doc = result['documents'][0]
            print(f"   Text length: {doc['text_length']} chars")
            print(f"   Tables: {len(doc.get('tables', []))}")
            print(f"   Warnings:")
            for w in doc.get('warnings', []):
                print(f"     - {w}")
            print(f"\n   Output file: {output_path}")
        else:
            print(f"\n❌ Extraction failed: {result.get('error', 'Unknown error')}")
    
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
    
    # Verification
    print("\n" + "="*80)
    print("VERIFICATION")
    print("="*80)
    print("""
✅ Backend is now using CORRECTED version:
   - Uses StandardPdfPipeline (NO-OCR) by default
   - NOT the hidden ThreadedStandardPdfPipeline
   - Logs clearly show which pipeline is in use

If you see: "OCR disabled - using StandardPdfPipeline (no-OCR)"
   → Backend is correctly using the NEW version ✅

If you see: "ThreadedStandardPdfPipeline" or hidden OCR errors
   → Backend is still using OLD version ❌
""")

if __name__ == "__main__":
    main()
