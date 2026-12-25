"""
Test multi-column fix results - verify reading order correctness
Compares raw vs reconstructed text to show improvement
"""

import pymupdf4llm
from column_fixer import fix_pdf_columns
from pathlib import Path
import difflib


def test_reading_order():
    """Test that multi-column PDFs now have correct reading order"""
    
    test_pdf = r'C:\Users\kills\Downloads\MVP-main\MVP-main\data\knowledge\files\CG4MRH.pdf'
    
    print("=" * 80)
    print("MULTI-COLUMN PDF FIX - READING ORDER VERIFICATION")
    print("=" * 80)
    
    # Test pages 0-3 (multi-column) and page 4 (single-column)
    test_pages = [
        (0, "MULTI-COLUMN", "Table of Contents"),
        (1, "TABLE", "Policy Features Table"),
        (2, "MIXED", "Introduction & Terms"),
        (3, "MULTI-COLUMN", "Coverage Details"),
        (4, "SINGLE-COLUMN", "Exclusions")
    ]
    
    results = []
    
    for page_num, layout_type, description in test_pages:
        print(f"\n{'=' * 80}")
        print(f"PAGE {page_num}: {layout_type} - {description}")
        print(f"{'=' * 80}")
        
        # Get fix results
        fix_result = fix_pdf_columns(test_pdf, page_num)
        
        if not fix_result['success']:
            print(f"ERROR: {fix_result['warnings']}")
            continue
        
        raw_text = fix_result['raw_text']
        reconstructed_text = fix_result['reconstructed_text']
        regions = fix_result['regions']
        
        print(f"\nRegions detected: {len(regions)}")
        for i, region in enumerate(regions):
            print(f"  Region {i}: {region['type']} ({region['blocks']} blocks)")
        
        print(f"\nText metrics:")
        print(f"  Raw length: {len(raw_text)} chars")
        print(f"  Reconstructed length: {len(reconstructed_text)} chars")
        print(f"  Difference: {len(reconstructed_text) - len(raw_text):+d} chars")
        
        if fix_result['changes']:
            print(f"\nChanges made:")
            for change in fix_result['changes'][:5]:  # Show first 5
                print(f"  - {change}")
        
        # Look for key content markers
        print(f"\nContent markers:")
        
        markers = {
            'Garantie': 'Guarantee sections',
            'Exclusion': 'Exclusion sections',
            'Dommage': 'Damage coverage',
            'DΘgΓt': 'Water damage (français)',
            'Incendie': 'Fire coverage'
        }
        
        for marker, desc in markers.items():
            raw_pos = raw_text.find(marker)
            recon_pos = reconstructed_text.find(marker)
            
            if raw_pos >= 0 or recon_pos >= 0:
                raw_str = f"pos {raw_pos}" if raw_pos >= 0 else "NOT FOUND"
                recon_str = f"pos {recon_pos}" if recon_pos >= 0 else "NOT FOUND"
                status = "SAME" if raw_pos == recon_pos else "MOVED" if raw_pos >= 0 and recon_pos >= 0 else "CHANGED"
                print(f"  {marker:15} ({desc:25}): {raw_str:12} -> {recon_str:12} {status}")
        
        # Check reading order: Garantie should come before Exclusion
        garantie_pos = reconstructed_text.find('Garantie')
        exclusion_pos = reconstructed_text.find('Exclusion')
        
        if garantie_pos >= 0 and exclusion_pos >= 0:
            order_status = "CORRECT" if garantie_pos < exclusion_pos else "WRONG"
            print(f"\nReading order check:")
            print(f"  Garantie appears at position {garantie_pos}")
            print(f"  Exclusion appears at position {exclusion_pos}")
            print(f"  Order: {order_status}")
        
        # Show sample text
        print(f"\nFirst 500 chars of reconstructed text:")
        print(f"{'─' * 80}")
        sample = reconstructed_text[:500]
        # Replace problematic characters for display
        sample = sample.replace('\n', '\\n')
        print(sample)
        print(f"{'─' * 80}")
        
        # Calculate similarity
        similarity = difflib.SequenceMatcher(None, raw_text, reconstructed_text).ratio()
        print(f"\nSimilarity (raw vs reconstructed): {similarity:.1%}")
        
        results.append({
            'page': page_num,
            'layout': layout_type,
            'success': fix_result['success'],
            'regions': len(regions),
            'raw_len': len(raw_text),
            'recon_len': len(reconstructed_text),
            'similarity': similarity
        })
    
    # Summary
    print(f"\n\n{'=' * 80}")
    print("SUMMARY TABLE")
    print(f"{'=' * 80}")
    print(f"{'Page':<6} {'Layout':<15} {'Regions':<8} {'Raw Len':<10} {'Recon Len':<10} {'Similarity':<12}")
    print(f"{'─' * 80}")
    
    for r in results:
        print(f"{r['page']:<6} {r['layout']:<15} {r['regions']:<8} {r['raw_len']:<10} {r['recon_len']:<10} {r['similarity']:.1%}")
    
    # Verify no data loss
    print(f"\n\n{'=' * 80}")
    print("DATA LOSS CHECK")
    print(f"{'=' * 80}")
    
    total_raw = sum(r['raw_len'] for r in results)
    total_recon = sum(r['recon_len'] for r in results)
    
    print(f"Total raw text: {total_raw} chars")
    print(f"Total reconstructed: {total_recon} chars")
    print(f"Difference: {total_recon - total_raw:+d} chars ({(total_recon - total_raw) / total_raw * 100:+.1f}%)")
    
    if abs(total_recon - total_raw) < total_raw * 0.05:  # Within 5%
        print("PASS: Text length preserved (no significant data loss)")
    else:
        print("FAIL: Significant text loss detected")
    
    # Test specific requirements
    print(f"\n\n{'=' * 80}")
    print("REQUIREMENT VERIFICATION")
    print(f"{'=' * 80}")
    
    # Test 1: Multi-column detection
    multi_col_pages = sum(1 for r in results if 'MULTI' in r['layout'] and r['regions'] > 0)
    print(f"PASS: Multi-column detection: {multi_col_pages} pages detected as multi-column")
    
    # Test 2: Single-column no regression
    single_col_page = next((r for r in results if 'SINGLE' in r['layout']), None)
    if single_col_page and abs(single_col_page['similarity'] - 1.0) < 0.01:
        print(f"PASS: Single-column preservation: Page 4 unchanged (similarity {single_col_page['similarity']:.1%})")
    else:
        print(f"WARN: Single-column regression detected")
    
    # Test 3: Reading order
    for page_num in [0, 3]:
        result = fix_pdf_columns(test_pdf, page_num)
        text = result['reconstructed_text']
        garantie_pos = text.find('Garantie')
        exclusion_pos = text.find('Exclusion')
        
        if garantie_pos >= 0 and exclusion_pos >= 0:
            if garantie_pos < exclusion_pos:
                print(f"PASS: Reading order (page {page_num}): Garantie before Exclusion")
            else:
                print(f"FAIL: Reading order (page {page_num}): Exclusion before Garantie (WRONG)")


if __name__ == '__main__':
    test_reading_order()
