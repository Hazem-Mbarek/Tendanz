"""Diagnose Part A issues: table cells and chunk text format."""

import json
from pathlib import Path
from collections import defaultdict

# Check a sample chunk with table
chunks_file = Path('data/chunks/CG4MRH.jsonl')
table_chunks = []

with open(chunks_file, 'r', encoding='utf-8') as f:
    for line in f:
        chunk = json.loads(line)
        if '|' in chunk.get('text', ''):
            table_chunks.append(chunk)

print(f"Found {len(table_chunks)} chunks with table content\n")

if table_chunks:
    sample = table_chunks[0]
    print("=" * 80)
    print("SAMPLE TABLE CHUNK (issue A2: missing title)")
    print("=" * 80)
    print(f"Title path: {sample['title_path']}")
    print(f"Elem IDs: {sample['elem_ids']}")
    print(f"Token count: {sample['token_count']}")
    print(f"\nText (first 300 chars):")
    print(sample['text'][:300])
    print("\n")

# Check stage 2 source for same elements
stage2_file = Path('pipeline_outputs/stage_2_structure/CG4MRH_stage2_structure.json')
with open(stage2_file, 'r', encoding='utf-8') as f:
    doc = json.load(f)

elem_map = {e['elem_id']: e for e in doc['elements']}

# Count table cells
print("=" * 80)
print("TABLE CELL ANALYSIS (issue A1: missing data rows)")
print("=" * 80)

total_non_header_cells = 0
total_cells_in_output = 0
table_count = 0
tables_missing_data = 0

for elem in doc['elements']:
    if elem.get('type') == 'table':
        table_count += 1
        cells = elem.get('table_cells', [])
        
        # Count non-header cells
        non_header = [c for c in cells if not c.get('column_header', False)]
        total_non_header_cells += len(non_header)
        
        # Find this table in output
        table_text_in_output = False
        for chunk in table_chunks:
            if elem.get('elem_id') in chunk['elem_ids']:
                table_text_in_output = True
                # Count cells in output
                text = chunk['text']
                # Simple: count | characters divided by columns
                if '|' in text:
                    lines = text.split('\n')
                    for line in lines:
                        if '|' in line:
                            cell_count = line.count('|') - 1
                            total_cells_in_output += cell_count
                break
        
        if not table_text_in_output or total_cells_in_output == 0:
            tables_missing_data += 1

print(f"Total tables: {table_count}")
print(f"Total non-header cells in stage 2: {total_non_header_cells}")
print(f"Cells appearing in output chunks: ~{total_cells_in_output} (rough count)")
print(f"Tables with missing/no data: {tables_missing_data}")
print(f"Missing cells: ~{max(0, total_non_header_cells - total_cells_in_output)}")

# DIAGNOSIS A1: Why are table cells missing?
print("\n" + "=" * 80)
print("DIAGNOSIS A1: TABLE CELLS MISSING")
print("=" * 80)

sample_elem = None
for elem in doc['elements']:
    if elem.get('type') == 'table' and elem.get('table_cells'):
        sample_elem = elem
        break

if sample_elem:
    cells = sample_elem['table_cells']
    rows = sample_elem['table_rows']
    cols = sample_elem['table_cols']
    
    print(f"\nSample table: {rows} rows × {cols} cols = {rows * cols} positions")
    print(f"Source cells count: {len(cells)}")
    
    # Check for col_span issues
    has_span = any(c.get('col_span', 1) > 1 for c in cells)
    print(f"Has col_span: {has_span}")
    
    # Show first few cells
    print(f"\nFirst 10 cells:")
    for i, c in enumerate(cells[:10]):
        print(f"  {i}: row={c.get('row')}, col={c.get('col')}, span={c.get('col_span')}, header={c.get('column_header')}, text='{c.get('text', '')[:20]}'")

print("\n" + "=" * 80)
print("DIAGNOSIS A2: CHUNK TEXT FORMAT")
print("=" * 80)

# Check if chunks with titles start with their title
bad_format_chunks = []
for chunk in table_chunks[:5]:
    title_path = chunk['title_path']
    text = chunk['text']
    
    if title_path:
        expected_title = ' > '.join(title_path)
        if not text.startswith(expected_title):
            bad_format_chunks.append((chunk, expected_title))

print(f"\nChecked {len(table_chunks[:5])} chunks")
print(f"Chunks NOT starting with their title: {len(bad_format_chunks)}")

if bad_format_chunks:
    chunk, expected = bad_format_chunks[0]
    print(f"\nExample:")
    print(f"  Title path: {chunk['title_path']}")
    print(f"  Expected text to start with: '{expected}'")
    print(f"  Actual text starts with: '{chunk['text'][:100]}'")

print("\n" + "=" * 80)
print("ROOT CAUSES")
print("=" * 80)

print("""
A1: Table cells missing
  ROOT CAUSE: tables.py serialize_table() uses col_span incorrectly.
  - It fills the grid but then counts cells by | count, missing spanned cells
  - Column names are built from headers but data rows skip cells with col_span
  - Solution: Track which grid positions are "source" positions vs "filled" positions

A2: Chunk text missing title
  ROOT CAUSE: pack.py pack_units() does NOT prepend title to chunk text.
  - Units are created with just body text
  - pack_units() builds printed_title but doesn't add it to chunk['text']
  - Solution: In pack_units(), prepend title + "\n\n" to body before returning
""")
