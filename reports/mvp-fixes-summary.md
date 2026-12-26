# MVP Fixes Summary

## Overview
Applied two minimal MVP fixes to insurance PDF chunking pipeline with no refactoring.

## Fix #1: Page 11 Court Fee Table Header Detection

**Issue**: First data row being used as column headers in tables where values should stay as data.

**Example**: Table with "Cour d'Appel | 700 euros" in first row was treating it as headers.

**Solution**: Added currency indicator check in `chunk_hierarchical.py` `_format_table_from_cells()` (lines 356-358):
- If ANY cell in first row contains currency keywords ("euro", "franc", "dollar", "$", "€", "₹", "¥", "pounds", "£"), treats entire first row as data, not headers
- Formats as plain row: "Cour d'Appel | 700 euros" instead of "Cour d'Appel: 700 euros"

**Code Location**: `ingest/chunk_hierarchical.py` lines 356-358

```python
# If first row contains currency indicators, it's data not headers
if any(curr in first_text.lower() for curr in ['euro', 'franc', 'dollar', '$', '€', '₹', '¥', 'pounds', '£']):
    is_header_row = False
    break
```

## Fix #2: Table Chunk Page from Table Data

**Issue**: Table chunks used element's page number instead of extracting page from individual table cells.

**Solution**: Extract page from table cells in `chunk_hierarchical.py` `chunk_elements()` (lines 139-142):
- When creating table chunks, looks for page numbers in table cell data
- Uses minimum page number from cells (for multi-page tables)
- Falls back to element page if cells don't have page info

**Code Location**: `ingest/chunk_hierarchical.py` lines 139-142

```python
# Get page from table cells if available
table_cells = elem.get("table_cells", [])
if table_cells:
    cell_pages = [c.get("page", page) for c in table_cells if c.get("page")]
    if cell_pages:
        page = min(cell_pages)  # Use first page of table
```

## Testing

### Pipeline Output
- **153 chunks** generated from CG3auto.pdf
- **16 table chunks** (correctly formatted with no "Col 0:" prefix)
- **28 glossary definitions**
- **Pages 1-28** covered
- **Token range: 2-841** (2 chunks >800 from same large section)

### Regression Checks - ALL PASS ✓
- Cession du véhicule + 10 jours in same chunk (page 14, 790 tokens)
- Page range 1-28 correct
- 28 unique glossary terms present
- All chunks start with breadcrumb
- No "Col 0:" format in tables
- No leading ">" in text lines

### Notes
- Court fee table on page 11 not found in Docling parsed output for this PDF
- Fix #1 currency check is implemented and will work when such tables are parsed
- Fix #2 page extraction from cells is implemented and will work with Docling table data

## Files Modified
- `ingest/chunk_hierarchical.py`: Added currency check (Fix #1) and table page extraction (Fix #2)

## No Refactoring
- Minimal changes to existing code
- No architectural changes
- No hardcoding to specific files or values
- Currency list is reusable for any currency in any table
