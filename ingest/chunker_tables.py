"""Step 4: Serialize tables into readable format."""

from typing import List, Dict, Tuple
import logging

logger = logging.getLogger(__name__)


def serialize_table(table_cells: List[Dict], table_rows: int, table_cols: int) -> List[str]:
    """
    Serialize table cells into lines.
    
    Algorithm:
    1. Fill grid from cells (respecting col_span and row_span)
    2. Identify header row(s) - leading rows where every non-empty cell has column_header
    3. Build column names from headers
    4. For each data row, output: "label | col: value | ..." with proper span handling
    
    Args:
        table_cells: List of cell dicts with row, col, col_span, row_span, text, column_header
        table_rows: Number of rows
        table_cols: Number of columns
    
    Returns:
        List of line strings
    """
    if not table_cells:
        return ["[Empty table]"]
    
    # Step 1: Fill grid - track both source cell and filled positions
    # grid[r][c] = {'text': str, 'is_header': bool, 'source_col': int}
    grid = [[{} for _ in range(table_cols)] for _ in range(table_rows)]
    
    for cell in table_cells:
        row = cell.get('row', 0)
        col = cell.get('col', 0)
        col_span = cell.get('col_span', 1)
        row_span = cell.get('row_span', 1)
        text = cell.get('text', '').strip()
        is_header = cell.get('column_header', False)
        
        # Fill all spanned positions with same text, tracking source column
        for r in range(row, min(row + row_span, table_rows)):
            for c in range(col, min(col + col_span, table_cols)):
                grid[r][c] = {
                    'text': text,
                    'is_header': is_header,
                    'source_col': col,  # Track original column
                }
    
    # Step 2: Identify header rows (LEADING rows where all non-empty cells are headers)
    header_rows = []
    for row_idx in range(table_rows):
        # Check if this is a header row (all non-empty cells have is_header)
        non_empty_cells = [grid[row_idx][c] for c in range(table_cols) if grid[row_idx][c].get('text')]
        if non_empty_cells and all(c.get('is_header') for c in non_empty_cells):
            header_rows.append(row_idx)
        else:
            # First non-header row ends header section
            break
    
    # Step 3: Build column names from header rows
    col_headers = {}  # col_idx -> name
    for col_idx in range(table_cols):
        header_texts = []
        for row_idx in header_rows:
            cell_text = grid[row_idx][col_idx].get('text', '').strip()
            if cell_text and cell_text not in header_texts:
                header_texts.append(cell_text)
        
        if header_texts:
            col_headers[col_idx] = ' / '.join(header_texts)
    
    # Step 4: Output data rows
    output_lines = []
    header_row_set = set(header_rows)
    
    for row_idx in range(table_rows):
        if row_idx in header_row_set:
            continue
        
        # Skip empty rows
        row_cells = [grid[row_idx][c] for c in range(table_cols)]
        if not any(c.get('text') for c in row_cells):
            continue
        
        # Build row output: "label | col_name: value | col_name: value | ..."
        row_parts = []
        seen_source_cols = set()  # Track which source columns we've already output
        
        for col_idx in range(table_cols):
            cell = grid[row_idx][col_idx]
            cell_text = cell.get('text', '').strip()
            source_col = cell.get('source_col', col_idx)
            col_name = col_headers.get(col_idx, '')
            
            if not cell_text:
                continue
            
            # Skip if this position came from same source cell as previous position
            if source_col in seen_source_cols:
                continue
            
            seen_source_cols.add(source_col)
            
            # Format: "col_name: value" or just "value" if no column name
            if col_name:
                row_parts.append(f"{col_name}: {cell_text}")
            else:
                row_parts.append(cell_text)
        
        if row_parts:
            output_lines.append(' | '.join(row_parts))
    
    # If no header rows and no data rows, just output column names once
    if not header_rows and not output_lines:
        if col_headers:
            return [' | '.join(col_headers.values())]
        return ["[Empty table]"]
    
    # If only header rows, output the names
    if not output_lines and col_headers:
        return [' | '.join(col_headers.values())]
    
    return output_lines if output_lines else ["[No data rows]"]


def extract_table_text(elem: Dict) -> str:
    """
    Extract and format table text from table element.
    
    Args:
        elem: Table element with table_cells, table_rows, table_cols
    
    Returns:
        Formatted table text
    """
    table_cells = elem.get('table_cells', [])
    table_rows = elem.get('table_rows', 0)
    table_cols = elem.get('table_cols', 0)
    
    if not table_cells or not table_rows or not table_cols:
        return "[Empty table]"
    
    lines = serialize_table(table_cells, table_rows, table_cols)
    return '\n'.join(lines)
