"""
Compare extraction output vs. ground truth statistics
"""

import json
from pathlib import Path

# Ground truth from reference benchmarks
ground_truth = {
    "CG1SNR": {
        "pages": 25,
        "text_characters": 133825,
        "words": 20434,
        "non_whitespace": 111280,
        "non_empty_lines": 3170
    },
    "CG2SR": {
        "pages": 5,
        "text_characters": 41799,
        "words": 6449,
        "non_whitespace": 34529,
        "non_empty_lines": 823
    },
    "CG2SR_no_ocr": {
        "pages": 5,
        "text_characters": 0,
        "words": 0,
        "non_whitespace": 0,
        "non_empty_lines": 0
    },
    "CG3auto": {
        "pages": 28,
        "text_characters": 163095,
        "words": 23889,
        "non_whitespace": 134993,
        "non_empty_lines": 3101
    },
    "CG4MRH": {
        "pages": 79,
        "text_characters": 323000,
        "words": 48324,
        "non_whitespace": 271630,
        "non_empty_lines": 4797
    }
}

# Map extraction files to document names
file_map = {
    "FILE_8B2595DF.json": "CG1SNR",
    "FILE_1451F4C5.json": "CG2SR",
    "FILE_94CBC2E5.json": "CG2SR_no_ocr",
    "FILE_91548A92.json": "CG3auto",
    "FILE_C2754FA6.json": "CG4MRH"
}

output_dir = Path(__file__).parent / "pdf_extraction_output"

print("\n" + "="*100)
print("TEXT EXTRACTION ACCURACY - COMPARING PIPELINE vs GROUND TRUTH")
print("="*100 + "\n")

total_chars_expected = 0
total_chars_extracted = 0
accuracy_scores = []

for json_file, doc_name in sorted(file_map.items()):
    json_path = output_dir / json_file
    
    if not json_path.exists():
        print(f"⚠️  {json_file} not found")
        continue
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    doc = data.get("documents", [{}])[0] if data.get("documents") else {}
    expected = ground_truth[doc_name]
    
    extracted_chars = doc.get("text_length", 0)
    expected_chars = expected["text_characters"]
    
    # Calculate extraction accuracy
    if expected_chars > 0:
        accuracy = (extracted_chars / expected_chars) * 100
    else:
        accuracy = 100.0 if extracted_chars == 0 else 0.0
    
    accuracy_scores.append(accuracy)
    total_chars_expected += expected_chars
    total_chars_extracted += extracted_chars
    
    # Determine status
    if abs(extracted_chars - expected_chars) < 5000:
        status = "✅ EXCELLENT"
        rating = "95-100%"
    elif abs(extracted_chars - expected_chars) < 15000:
        status = "✅ GOOD"
        rating = "85-94%"
    elif abs(extracted_chars - expected_chars) < 30000:
        status = "⚠️  ACCEPTABLE"
        rating = "70-84%"
    elif extracted_chars == 0 and expected_chars == 0:
        status = "⚪ SCANNED"
        rating = "N/A (OCR needed)"
    else:
        status = "❌ POOR"
        rating = "<70%"
    
    diff = extracted_chars - expected_chars
    diff_pct = (diff / expected_chars * 100) if expected_chars > 0 else 0
    
    print(f"{doc_name}.pdf")
    print(f"  Expected: {expected_chars:,} chars | Extracted: {extracted_chars:,} chars")
    print(f"  Difference: {diff:+,} chars ({diff_pct:+.1f}%)")
    print(f"  Pages: {expected['pages']} | Words expected: {expected['words']:,}")
    print(f"  Status: {status} ({rating})")
    print()

print("="*100)
print("SUMMARY")
print("="*100 + "\n")

overall_accuracy = (total_chars_extracted / total_chars_expected * 100) if total_chars_expected > 0 else 0
average_accuracy = sum(accuracy_scores) / len(accuracy_scores) if accuracy_scores else 0

print(f"Total characters expected: {total_chars_expected:,}")
print(f"Total characters extracted: {total_chars_extracted:,}")
print(f"Overall extraction accuracy: {overall_accuracy:.1f}%")
print(f"Average per-file accuracy: {average_accuracy:.1f}%")
print(f"\nAccuracy breakdown:")

# Count by accuracy level
excellent = sum(1 for acc in accuracy_scores if acc >= 95)
good = sum(1 for acc in accuracy_scores if 85 <= acc < 95)
acceptable = sum(1 for acc in accuracy_scores if 70 <= acc < 85)
poor = sum(1 for acc in accuracy_scores if 0 < acc < 70)
scanned = sum(1 for acc in accuracy_scores if acc == 100 and total_chars_extracted == 0)

print(f"  Excellent (95-100%): {excellent} files")
print(f"  Good (85-94%):       {good} files")
print(f"  Acceptable (70-84%): {acceptable} files")
print(f"  Poor (<70%):         {poor} files")
print(f"  Scanned (needs OCR): {scanned} files")

print("\n" + "="*100)
print("DETAILED COMPARISON TABLE")
print("="*100 + "\n")

print(f"{'File':<20} {'Expected':<15} {'Extracted':<15} {'Delta':<15} {'Accuracy':<12} {'Status':<20}")
print("-" * 100)

for json_file, doc_name in sorted(file_map.items()):
    json_path = output_dir / json_file
    
    if not json_path.exists():
        continue
    
    with open(json_path, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    doc = data.get("documents", [{}])[0] if data.get("documents") else {}
    expected = ground_truth[doc_name]
    
    extracted_chars = doc.get("text_length", 0)
    expected_chars = expected["text_characters"]
    
    if expected_chars > 0:
        accuracy = (extracted_chars / expected_chars) * 100
    else:
        accuracy = 100.0 if extracted_chars == 0 else 0.0
    
    diff = extracted_chars - expected_chars
    
    if accuracy >= 95:
        status = "✅ EXCELLENT"
    elif accuracy >= 85:
        status = "✅ GOOD"
    elif accuracy >= 70:
        status = "⚠️  ACCEPTABLE"
    elif extracted_chars == 0 and expected_chars == 0:
        status = "⚪ SCANNED"
    else:
        status = "❌ POOR"
    
    print(f"{doc_name:<20} {expected_chars:>13,} {extracted_chars:>13,} {diff:>13,} {accuracy:>9.1f}% {status:<20}")

print()
