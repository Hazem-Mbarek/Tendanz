#!/usr/bin/env python3
"""
Extract all test PDFs using Docling and save to pdf_extraction_output folder.
"""

from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pdf_ingestion.docling_extractor import DoclingExtractor


def main():
    test_pdfs = [
        "CG1SNR.pdf",
        "CG2SR.pdf",
        "CG2SR_no_ocr.pdf",
        "CG3auto.pdf",
        "CG4MRH.pdf",
    ]
    
    data_dir = Path(__file__).parent.parent / "data/knowledge/files"
    output_dir = Path(__file__).parent / "pdf_extraction_output"
    
    print("\n" + "=" * 80)
    print("EXTRACTING ALL PDFs WITH DOCLING")
    print("=" * 80)
    
    results = []
    
    for pdf_name in test_pdfs:
        pdf_path = data_dir / pdf_name
        
        if not pdf_path.exists():
            print(f"\n{pdf_name:20} NOT FOUND")
            continue
        
        print(f"\n{pdf_name:20} ", end="", flush=True)
        
        try:
            extractor = DoclingExtractor(pdf_path, ocr_enabled=False)  # ← NO OCR
            success, output_path, extraction_result = extractor.process()
            
            if success:
                doc = extraction_result['documents'][0] if extraction_result.get('documents') else {}
                text_len = doc.get('text_length', 0)
                tables = len(doc.get('tables', []))
                print(f"OK | {text_len:7,} chars | {tables:2} tables")
                results.append((pdf_name, True, output_path))
            else:
                print(f"FAILED")
                results.append((pdf_name, False, None))
        
        except Exception as e:
            print(f"ERROR: {str(e)[:60]}")
            results.append((pdf_name, False, None))
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    successful = sum(1 for _, success, _ in results if success)
    
    print(f"\nSuccessful: {successful}/{len(results)}")
    
    if successful > 0:
        print("\nOutput files:")
        for pdf_name, success, output_path in results:
            if success:
                size_kb = output_path.stat().st_size / 1024
                print(f"  {output_path.name:20} ({size_kb:7.1f} KB)")
    
    print(f"\nAll outputs in: {output_dir}")


if __name__ == "__main__":
    main()
