"""
Integration Test: PDF Extraction Pipeline + Backend Integration
Tests the complete flow: file upload -> extraction -> JSON output
"""

import json
import sys
from pathlib import Path
from src.pdf_ingestion.pipeline import process_pdf

def test_pipeline_integration():
    """Test the complete pipeline with a real PDF."""
    
    # Look for PDFs in common locations
    possible_pdfs = [
        Path(__file__).parent / "CG4MRH.pdf",
        Path(__file__).parent.parent / "data/knowledge/files" / "1798060581948-CG4MRH.pdf",
        Path(__file__).parent.parent / "data/knowledge/cmr" / "cmr.pdf",
    ]
    
    test_pdf = None
    for pdf in possible_pdfs:
        if pdf.exists():
            test_pdf = pdf
            break
    
    if not test_pdf:
        print("ERROR: No test PDF found in common locations")
        print("Searched:")
        for pdf in possible_pdfs:
            print(f"  - {pdf}")
        return False
    
    print(f"\n{'='*60}")
    print("INTEGRATION TEST: PDF EXTRACTION PIPELINE")
    print(f"{'='*60}")
    print(f"Test file: {test_pdf.name}")
    print(f"File size: {test_pdf.stat().st_size / 1024 / 1024:.2f} MB")
    
    # Run extraction
    success, result, output_path = process_pdf(str(test_pdf))
    
    if not success:
        print(f"\n[FAILED] Extraction failed")
        print(f"Error: {result.get('error', 'Unknown error')}")
        return False
    
    print(f"\n[SUCCESS] Extraction completed")
    print(f"Output: {output_path}")
    
    # Verify output
    if not Path(output_path).exists():
        print(f"[FAILED] Output file not found: {output_path}")
        return False
    
    # Load and verify JSON
    with open(output_path, 'r', encoding='utf-8') as f:
        output_json = json.load(f)
    
    # Check structure
    checks = {
        "schema_version": output_json.get("schema_version"),
        "file_id": output_json.get("file", {}).get("file_id"),
        "document_count": len(output_json.get("documents", [])),
        "has_language": output_json.get("documents", [{}])[0].get("language") is not None,
        "has_category": output_json.get("documents", [{}])[0].get("category") is not None,
        "has_document_type": output_json.get("documents", [{}])[0].get("document_type") is not None,
        "has_coverage": output_json.get("documents", [{}])[0].get("coverage_completeness") is not None,
    }
    
    print(f"\nVERIFICATION:")
    all_pass = True
    for check_name, check_value in checks.items():
        status = "OK" if check_value else "FAIL"
        print(f"  [{status}] {check_name}: {check_value}")
        if not check_value:
            all_pass = False
    
    # Show classification details
    if output_json.get("documents"):
        doc = output_json["documents"][0]
        print(f"\nCLASSIFICATION (Generic, Non-Hardcoded):")
        print(f"  Language: {doc.get('language', 'unknown')}")
        print(f"  Category: {doc.get('category', {}).get('value', 'unknown')} ({doc.get('category', {}).get('confidence', 'unknown')})")
        print(f"  Type: {doc.get('document_type', {}).get('value', 'unknown')} ({doc.get('document_type', {}).get('confidence', 'unknown')})")
        print(f"  Coverage: {doc.get('coverage_completeness', 'unknown')}")
        print(f"  Headings: {len(doc.get('headings', []))}")
        print(f"  Tables: {len(doc.get('tables', []))}")
        print(f"  Text length: {doc.get('text_length', 0)} characters")
    
    return all_pass


if __name__ == "__main__":
    try:
        success = test_pipeline_integration()
        if success:
            print(f"\n{'='*60}")
            print("ALL TESTS PASSED")
            print(f"{'='*60}")
            sys.exit(0)
        else:
            print(f"\n{'='*60}")
            print("TESTS FAILED")
            print(f"{'='*60}")
            sys.exit(1)
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)
