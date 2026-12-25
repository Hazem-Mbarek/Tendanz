"""
Table Extraction Module
Extracts tables from PDF using Docling (Phase 1-3 implementation).
Provides structured JSON with cells, grid, and metadata.
"""

from typing import Dict, Any, List
import json
from pathlib import Path
from datetime import datetime


def extract_tables_from_pdf(file_path: Path) -> Dict[str, Any]:
    """
    Main function to extract tables from PDF using Docling.
    
    Returns extraction result with structured tables in normalized format:
    {
        "table_id": "table_0",
        "row_count": 27,
        "column_count": 8,
        "cells": [{"cell_id", "row", "col", "row_span", "col_span", "text", "role", "bbox"}],
        "grid": [["c0", "c0", "c1", ...], ...],
        "quality": {"status": "complete", "flags": []}
    }
    """
    try:
        # Try to use Docling extractor (Phase 1-3 implementation)
        from docling_extractor import DoclingExtractor
        
        extractor = DoclingExtractor(Path(file_path))
        success, output_path, result = extractor.process()
        
        if success and result.get('documents'):
            doc = result['documents'][0]
            tables = doc.get('tables', [])
            warnings = doc.get('warnings', [])
            
            # Enhance tables with legacy format compatibility
            enhanced_tables = []
            for table in tables:
                enhanced_table = {
                    # New structured format (Phase 1-3)
                    "table_id": table.get("table_id"),
                    "page": table.get("page"),
                    "row_count": table.get("row_count"),
                    "column_count": table.get("column_count"),
                    "cells": table.get("cells", []),
                    "grid": table.get("grid", []),
                    "quality": table.get("quality", {}),
                    
                    # Legacy format for backward compatibility
                    "headers": _extract_headers_from_cells(table.get("cells", [])),
                    "rows": _extract_rows_from_cells(table.get("cells", []), table.get("row_count", 0)),
                    "extraction_method": "docling",
                    "bbox": table.get("bbox")
                }
                enhanced_tables.append(enhanced_table)
            
            return {
                "success": True,
                "tables": enhanced_tables,
                "table_count": len(enhanced_tables),
                "warnings": warnings,
                "extraction_method": "docling_phase1to3",
                "output_path": str(output_path) if output_path else None
            }
        else:
            raise Exception("Docling extraction failed or returned empty result")
    
    except ImportError:
        # Fallback: Docling not available, use legacy pymupdf4llm
        print("[TABLES] Docling extractor not available, falling back to legacy pymupdf4llm")
        return _extract_tables_legacy(file_path)
    except Exception as e:
        print(f"[TABLES] Docling extraction error: {str(e)}, falling back to legacy")
        return _extract_tables_legacy(file_path)


def _extract_headers_from_cells(cells: List[Dict]) -> List[str]:
    """Extract column headers from cells (first row with column_header role)."""
    headers = {}
    for cell in cells:
        if cell.get('role') == 'column_header' and cell.get('row') == 0:
            headers[cell.get('col', 0)] = cell.get('text', '')
    
    # Sort by column index
    if headers:
        return [headers[i] for i in sorted(headers.keys())]
    return []


def _extract_rows_from_cells(cells: List[Dict], row_count: int) -> List[Dict]:
    """Extract data rows from cells (skip header row)."""
    rows = []
    headers = _extract_headers_from_cells(cells)
    
    if not headers:
        return rows
    
    # Group cells by row (skip row 0 which is headers)
    for row_idx in range(1, row_count):
        row_dict = {}
        row_cells = [c for c in cells if c.get('row') == row_idx]
        
        for cell in row_cells:
            col_idx = cell.get('col', 0)
            if col_idx < len(headers):
                header = headers[col_idx]
                row_dict[header] = cell.get('text', '')
        
        if row_dict:
            rows.append(row_dict)
    
    return rows


def _extract_tables_legacy(file_path: Path) -> Dict[str, Any]:
    """
    Fallback: Extract tables using pymupdf4llm (legacy method).
    Used if Docling is not available.
    """
    warnings = []
    tables = []
    
    try:
        import fitz  # pymupdf
        doc = fitz.open(str(file_path))
        
        for page_num in range(len(doc)):
            page = doc[page_num]
            
            try:
                table_list = page.find_tables()
                
                for table_idx, table in enumerate(table_list.tables):
                    table_data = _parse_table_legacy(table, page_num + 1)
                    if table_data:
                        tables.append(table_data)
            
            except Exception as e:
                warnings.append(f"Could not extract tables from page {page_num + 1}: {str(e)}")
        
        doc.close()
        
    except Exception as e:
        warnings.append(f"Legacy table extraction failed: {str(e)}")
    
    return {
        "success": len(warnings) == 0,
        "tables": tables,
        "table_count": len(tables),
        "warnings": warnings,
        "extraction_method": "pymupdf4llm_legacy",
        "note": "Using legacy extraction method (Docling not available)"
    }


def _parse_table_legacy(table: Any, page_num: int) -> Dict[str, Any]:
    """Parse a table detected by pymupdf (legacy method)."""
    try:
        rows = table.extract()
        
        if not rows:
            return None
        
        headers = rows[0]
        data_rows = rows[1:]
        
        headers_clean = [_clean_cell(h) for h in headers]
        rows_clean = [[_clean_cell(cell) for cell in row] for row in data_rows]
        
        return {
            "pdf_page": page_num,
            "title": f"Table on page {page_num}",
            "headers": headers_clean,
            "rows": rows_clean,
            "row_count": len(rows_clean),
            "column_count": len(headers_clean),
            "extraction_method": "pymupdf4llm_legacy",
            "bbox": None
        }
    
    except Exception as e:
        print(f"Could not parse legacy table on page {page_num}: {str(e)}")
        return None


def _clean_cell(cell: Any) -> str:
    """Clean cell content to string."""
    import re
    if cell is None:
        return ""
    cell_str = str(cell).strip()
    cell_str = re.sub(r'\s+', ' ', cell_str)
    return cell_str
