"""
Detailed Analysis: Where the pipeline did not perform well
"""

import json
from pathlib import Path

def analyze_extraction(json_file):
    """Analyze extraction quality and identify issues."""
    
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    doc = data.get("documents", [{}])[0] if data.get("documents") else {}
    file_info = data.get("file", {})
    
    issues = []
    warnings = []
    
    # Check 1: Text extraction
    text_length = doc.get("text_length", 0)
    page_count = file_info.get("page_count", 0)
    avg_chars_per_page = text_length / page_count if page_count > 0 else 0
    
    if text_length == 0:
        issues.append("❌ NO TEXT EXTRACTED - Likely scanned PDF without OCR support")
    elif avg_chars_per_page < 500:
        warnings.append(f"⚠️  LOW TEXT DENSITY - {avg_chars_per_page:.0f} chars/page (usually 1000-3000)")
    
    # Check 2: Classification confidence
    category = doc.get("category", {})
    if category.get("confidence") == "low" and category.get("value") != "unknown":
        warnings.append(f"⚠️  LOW CONFIDENCE CATEGORY - Classified as '{category['value']}' but only low confidence")
    
    if category.get("value") == "unknown":
        issues.append("❌ CATEGORY NOT DETECTED - Could not identify document type")
    
    # Check 3: Structure detection
    headings = len(doc.get("headings", []))
    if headings == 0 and text_length > 0:
        warnings.append("⚠️  NO HEADINGS DETECTED - Document has text but no recognized structure")
    
    # Check 4: Table extraction
    tables = len(doc.get("tables", []))
    if tables == 0 and page_count > 20:
        warnings.append(f"⚠️  NO TABLES FOUND - Large document ({page_count} pages) but no tables extracted")
    
    # Check 5: Document type classification
    doc_type = doc.get("document_type", {})
    if doc_type.get("value") == "mixed" or doc_type.get("value") == "unknown":
        warnings.append(f"⚠️  UNCLEAR DOCUMENT TYPE - Classified as '{doc_type.get('value')}'")
    
    # Check 6: Language detection
    if doc.get("language") == "unknown":
        issues.append("❌ LANGUAGE NOT DETECTED - Could be non-French text extraction issue")
    
    return {
        "critical_issues": issues,
        "warnings": warnings,
        "text_length": text_length,
        "avg_chars_per_page": avg_chars_per_page,
        "page_count": page_count,
        "headings_count": headings,
        "tables_count": tables,
        "category": category.get("value"),
        "language": doc.get("language"),
        "coverage": doc.get("coverage_completeness")
    }


# Analyze all extraction outputs
output_dir = Path(__file__).parent / "pdf_extraction_output"
json_files = sorted(output_dir.glob("FILE_*.json"), key=lambda x: x.stat().st_mtime, reverse=True)[:5]

print("\n" + "="*80)
print("DETAILED PERFORMANCE ANALYSIS - WHERE DID IT NOT WORK?")
print("="*80 + "\n")

for i, json_file in enumerate(json_files, 1):
    result = analyze_extraction(json_file)
    
    print(f"{i}. {json_file.name}")
    print(f"   Document: {result['page_count']} pages, {result['text_length']} chars ({result['avg_chars_per_page']:.0f} chars/page)")
    print(f"   Classification: {result['category']} | Language: {result['language']} | Coverage: {result['coverage']}")
    print(f"   Structure: {result['headings_count']} headings, {result['tables_count']} tables")
    
    if result['critical_issues']:
        print(f"   ISSUES:")
        for issue in result['critical_issues']:
            print(f"      {issue}")
    
    if result['warnings']:
        print(f"   WARNINGS:")
        for warning in result['warnings']:
            print(f"      {warning}")
    
    if not result['critical_issues'] and not result['warnings']:
        print(f"   ✅ NO ISSUES - Extraction performed well")
    
    print()

print("="*80)
print("SUMMARY OF ISSUES")
print("="*80 + "\n")

# Count issues
all_results = [analyze_extraction(f) for f in json_files]

critical_count = sum(len(r['critical_issues']) for r in all_results)
warning_count = sum(len(r['warnings']) for r in all_results)
no_text = sum(1 for r in all_results if r['text_length'] == 0)
low_confidence = sum(1 for r in all_results if any("LOW CONFIDENCE" in w for w in r['warnings']))
no_headings = sum(1 for r in all_results if r['headings_count'] == 0 and r['text_length'] > 0)

print(f"Critical Issues: {critical_count}")
print(f"Warnings: {warning_count}")
print(f"\nBreakdown:")
print(f"  • PDFs with NO TEXT extraction: {no_text}")
print(f"  • PDFs with low confidence classification: {low_confidence}")
print(f"  • PDFs with no heading detection (but has text): {no_headings}")
