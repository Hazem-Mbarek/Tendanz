"""Test multi-column detection in insurance PDFs"""
import pymupdf
import sys
from pathlib import Path
from collections import defaultdict

def analyze_page_layout(pdf_path, page_num=0):
    """Analyze if a PDF page has multi-column layout"""
    doc = pymupdf.open(str(pdf_path))
    page = doc[page_num]
    
    # Get text with bbox info
    text_dict = page.get_text('dict')
    blocks = text_dict['blocks']
    
    # Collect all x-coordinates and text
    x_coords = []
    text_items = []
    
    for block in blocks:
        if 'lines' in block:
            for line in block['lines']:
                for span in line['spans']:
                    if 'text' in span and span['text'].strip():
                        x0 = span['bbox'][0]
                        y0 = span['bbox'][1]
                        text = span['text'].strip()
                        
                        x_coords.append(round(x0))
                        text_items.append({
                            'x': x0,
                            'y': y0,
                            'text': text
                        })
    
    # Find column boundaries (gaps in x-coordinates)
    x_unique = sorted(set(x_coords))
    
    # Detect columns by finding largest gaps
    if len(x_unique) > 1:
        gaps = []
        for i in range(len(x_unique) - 1):
            gap = x_unique[i+1] - x_unique[i]
            if gap > 50:  # Significant gap = column boundary
                gaps.append((x_unique[i], x_unique[i+1], gap))
        
        is_multicolumn = len(gaps) > 0
    else:
        is_multicolumn = False
        gaps = []
    
    doc.close()
    
    return {
        'page': page_num,
        'total_blocks': len(blocks),
        'text_items': len(text_items),
        'x_positions': len(x_unique),
        'is_multicolumn': is_multicolumn,
        'column_gaps': gaps,
        'sample_items': text_items[:5]
    }


if __name__ == '__main__':
    pdf_path = r'C:\Users\kills\Downloads\MVP-main\MVP-main\data\knowledge\files\CG4MRH.pdf'
    
    print(f"Testing: {Path(pdf_path).name}")
    
    result = analyze_page_layout(pdf_path)
    
    print(f"\nPage 0 Analysis:")
    print(f"  Total blocks: {result['total_blocks']}")
    print(f"  Text items: {result['text_items']}")
    print(f"  Unique X-positions: {result['x_positions']}")
    print(f"  Multi-column: {'YES' if result['is_multicolumn'] else 'NO'}")
    
    if result['column_gaps']:
        print(f"\n  Column boundaries found:")
        for left, right, gap in result['column_gaps']:
            print(f"    Gap between X={left} and X={right} (size: {gap})")
    
    print(f"\n  First 5 text items:")
    for item in result['sample_items']:
        print(f"    X={item['x']:7.1f} Y={item['y']:7.1f} | {item['text'][:40]}")
    
    # Test a few pages to see if it's consistent
    print(f"\n\nTesting first 5 pages for multi-column layout:")
    for page_num in range(min(5, 79)):
        result = analyze_page_layout(pdf_path, page_num)
        status = "MULTI-COL" if result['is_multicolumn'] else "SINGLE-COL"
        print(f"  Page {page_num}: {status} ({result['text_items']} text items)")
