"""
Table Extraction Module
Extracts tables from PDF with structure preservation.
"""

from typing import Dict, Any, List
import re
import pymupdf4llm
from pathlib import Path


class TableExtractor:
    """Extracts and structures tables from PDFs."""
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.warnings: List[str] = []
    
    def extract_tables(self) -> List[Dict[str, Any]]:
        """
        Extract tables from PDF using pymupdf4llm.
        Returns list of table dictionaries.
        """
        tables = []
        
        try:
            import fitz  # pymupdf
            doc = fitz.open(str(self.file_path))
            
            for page_num in range(len(doc)):
                page = doc[page_num]
                
                # Extract tables using fitz table detection
                try:
                    table_list = page.find_tables()
                    
                    for table_idx, table in enumerate(table_list.tables):
                        table_data = self._parse_table(table, page_num + 1)
                        if table_data:
                            tables.append(table_data)
                
                except Exception as e:
                    self.warnings.append(f"Could not extract tables from page {page_num + 1}: {str(e)}")
            
            doc.close()
            
        except Exception as e:
            self.warnings.append(f"Table extraction failed: {str(e)}")
        
        return tables
    
    def _parse_table(self, table: Any, page_num: int) -> Dict[str, Any]:
        """Parse a detected table into structured format."""
        try:
            # Get table data
            rows = table.extract()
            
            if not rows:
                return None
            
            # Identify headers (first row)
            headers = rows[0]
            data_rows = rows[1:]
            
            # Clean cells
            headers_clean = [self._clean_cell(h) for h in headers]
            rows_clean = [[self._clean_cell(cell) for cell in row] for row in data_rows]
            
            return {
                "pdf_page": page_num,
                "title": f"Table on page {page_num}",
                "headers": headers_clean,
                "rows": rows_clean,
                "row_count": len(rows_clean),
                "column_count": len(headers_clean),
                "extraction_method": "native",
                "bbox": None  # Could add coordinates if needed
            }
        
        except Exception as e:
            self.warnings.append(f"Could not parse table on page {page_num}: {str(e)}")
            return None
    
    def _clean_cell(self, cell: Any) -> str:
        """Clean cell content to string."""
        if cell is None:
            return ""
        cell_str = str(cell).strip()
        # Remove multiple spaces
        cell_str = re.sub(r'\s+', ' ', cell_str)
        return cell_str


def extract_tables_from_pdf(file_path: Path) -> Dict[str, Any]:
    """
    Main function to extract tables from PDF.
    Returns extraction result with tables list and warnings.
    """
    extractor = TableExtractor(file_path)
    tables = extractor.extract_tables()
    
    return {
        "success": len(extractor.warnings) == 0,
        "tables": tables,
        "table_count": len(tables),
        "warnings": extractor.warnings
    }
