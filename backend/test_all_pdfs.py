"""
Batch Test: Extract all 5 PDFs and report results
"""

import json
import sys
from pathlib import Path
from src.pdf_ingestion.pipeline import process_pdf

def test_pdf(pdf_path):
    """Test extraction on a single PDF and return results."""
    pdf_path = Path(pdf_path)
    
    if not pdf_path.exists():
        return {
            "file": pdf_path.name,
            "size_mb": 0,
            "status": "FAILED",
            "error": "File not found"
        }
    
    size_mb = round(pdf_path.stat().st_size / (1024 * 1024), 2)
    
    print(f"\n{'='*70}")
    print(f"Testing: {pdf_path.name} ({size_mb} MB)")
    print(f"{'='*70}")
    
    try:
        success, result, output_path = process_pdf(str(pdf_path))
        
        if not success:
            return {
                "file": pdf_path.name,
                "size_mb": size_mb,
                "status": "FAILED",
                "error": result.get("error", "Unknown error")
            }
        
        # Load extraction output
        with open(output_path, 'r', encoding='utf-8') as f:
            extraction = json.load(f)
        
        doc = extraction.get("documents", [{}])[0] if extraction.get("documents") else {}
        
        return {
            "file": pdf_path.name,
            "size_mb": size_mb,
            "status": "SUCCESS",
            "pages": extraction.get("file", {}).get("page_count", 0),
            "language": doc.get("language", "unknown"),
            "category": {
                "value": doc.get("category", {}).get("value", "unknown"),
                "confidence": doc.get("category", {}).get("confidence", "unknown")
            },
            "document_type": {
                "value": doc.get("document_type", {}).get("value", "unknown"),
                "confidence": doc.get("document_type", {}).get("confidence", "unknown")
            },
            "coverage": doc.get("coverage_completeness", "unknown"),
            "text_length": doc.get("text_length", 0),
            "headings_count": len(doc.get("headings", [])),
            "tables_count": len(doc.get("tables", [])),
            "sections_count": len(doc.get("sections", [])),
            "extraction_file": Path(output_path).name
        }
    
    except Exception as e:
        return {
            "file": pdf_path.name,
            "size_mb": size_mb,
            "status": "FAILED",
            "error": str(e)
        }


def main():
    files_dir = Path(__file__).parent.parent / "data/knowledge/files"
    
    # Find all PDFs (get latest uploaded ones)
    pdfs = sorted([f for f in files_dir.glob("*.pdf")], key=lambda x: x.stat().st_mtime, reverse=True)
    
    if len(pdfs) < 5:
        print(f"WARNING: Expected 5 PDFs, found {len(pdfs)}")
    
    # Test each PDF
    results = []
    for pdf in pdfs[:5]:
        result = test_pdf(str(pdf))
        results.append(result)
    
    # Print summary
    print(f"\n\n{'='*70}")
    print("BATCH TEST RESULTS - ALL 5 PDFs")
    print(f"{'='*70}\n")
    
    for i, result in enumerate(results, 1):
        print(f"{i}. {result['file']} ({result['size_mb']} MB)")
        print(f"   Status: {result['status']}")
        
        if result['status'] == 'SUCCESS':
            print(f"   Pages: {result['pages']}")
            print(f"   Language: {result['language']}")
            print(f"   Category: {result['category']['value']} ({result['category']['confidence']})")
            print(f"   Type: {result['document_type']['value']} ({result['document_type']['confidence']})")
            print(f"   Coverage: {result['coverage']}")
            print(f"   Text: {result['text_length']} chars")
            print(f"   Headings: {result['headings_count']} | Tables: {result['tables_count']} | Sections: {result['sections_count']}")
            print(f"   Output: {result['extraction_file']}")
        else:
            print(f"   Error: {result.get('error', 'Unknown error')}")
        
        print()
    
    # Summary stats
    successful = sum(1 for r in results if r['status'] == 'SUCCESS')
    failed = sum(1 for r in results if r['status'] == 'FAILED')
    
    print(f"{'='*70}")
    print(f"SUMMARY: {successful} successful, {failed} failed")
    print(f"{'='*70}")
    
    return failed == 0


if __name__ == "__main__":
    success = main()
    sys.exit(0 if success else 1)
