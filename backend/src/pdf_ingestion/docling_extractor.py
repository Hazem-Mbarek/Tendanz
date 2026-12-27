"""
Docling PDF Extraction Module — Phase 1-3 Implementation

Extracts PDFs with structured table support using Docling neural models.
Serializes to normalized JSON schema with cells, grid, and comprehensive metadata.

Reference: reports/plan.md, reports/PHASE_1_TO_3_IMPLEMENTATION_SUMMARY.md
"""

import json
import hashlib
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple, List, Optional
from collections import Counter


class DoclingExtractor:
    """
    Docling-based PDF extraction with structured table support.
    Implements Phase 1-3 from plan.md.
    """
    
    def __init__(self, file_path: Path, ocr_enabled: bool = False):
        self.file_path = Path(file_path)
        self.pdf_name = self.file_path.stem  # Filename without extension
        self.warnings: List[str] = []
        self.ocr_enabled = ocr_enabled
        
        try:
            from docling.document_converter import DocumentConverter
            from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
            from docling.datamodel.pipeline_options import ThreadedPdfPipelineOptions
            from docling.datamodel.base_models import InputFormat
            from docling.document_converter import PdfFormatOption
            from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline
            from docling.pipeline.threaded_standard_pdf_pipeline import ThreadedStandardPdfPipeline
            
            # Detect GPU
            device = self._detect_gpu()
            
            # Configure pipeline - choose based on OCR setting
            accelerator_options = AcceleratorOptions(device=device)
            pipeline_options = ThreadedPdfPipelineOptions(
                accelerator_options=accelerator_options,
                layout_batch_size=64 if device == AcceleratorDevice.CUDA else 4,
                table_batch_size=4,
            )
            
            # Choose pipeline based on OCR flag
            if ocr_enabled:
                pipeline_options.ocr_batch_size = 64 if device == AcceleratorDevice.CUDA else 4
                pipeline_cls = ThreadedStandardPdfPipeline
                self.warnings.append(f"OCR enabled - using ThreadedStandardPdfPipeline")
            else:
                pipeline_cls = StandardPdfPipeline
                self.warnings.append(f"OCR disabled - using StandardPdfPipeline (no-OCR)")
            
            # Create converter
            self.converter = DocumentConverter(
                format_options={
                    InputFormat.PDF: PdfFormatOption(
                        pipeline_cls=pipeline_cls,
                        pipeline_options=pipeline_options,
                    )
                }
            )
        except ImportError as e:
            raise ImportError(f"Docling not installed. Install with: pip install docling ({e})")
    
    def _detect_gpu(self):
        """Detect if CUDA/GPU is available."""
        try:
            from docling.datamodel.accelerator_options import AcceleratorDevice
            import torch
            if torch.cuda.is_available():
                device_name = torch.cuda.get_device_name(0)
                cuda_version = torch.version.cuda
                print(f"[GPU] CUDA detected: {device_name} (CUDA {cuda_version})")
                return AcceleratorDevice.CUDA
        except ImportError:
            pass
        except Exception as e:
            print(f"[GPU] Error detecting CUDA: {e}")
        
        print(f"[GPU] Using CPU")
        from docling.datamodel.accelerator_options import AcceleratorDevice
        return AcceleratorDevice.CPU
    
    def process(self) -> Tuple[bool, Optional[Path], Dict[str, Any]]:
        """
        Main extraction process.
        Returns: (success, output_path, extraction_result)
        """
        try:
            extraction_result = self.extract()
            
            # Save output
            output_path = self._save_output(extraction_result)
            
            return True, output_path, extraction_result
        
        except Exception as e:
            self.warnings.append(f"Extraction error: {str(e)}")
            return False, None, {"error": str(e), "warnings": self.warnings}
    
    def extract(self) -> Dict[str, Any]:
        """
        Extract PDF using Docling.
        Returns structured dictionary.
        """
        try:
            print(f"[DOCLING] Converting {self.file_path.name}...")
            print(f"[DOCLING] OCR mode: {'ENABLED' if self.ocr_enabled else 'DISABLED (no-OCR)'}")
            print(f"[DOCLING] Pipeline: {self.warnings[-1] if self.warnings else 'Unknown'}")
            
            # Convert using Docling
            result = self.converter.convert(str(self.file_path))
            doc = result.document
            
            # Extract components
            markdown_text = doc.export_to_markdown()
            tables = self._extract_tables(doc)
            list_items = self._extract_list_items(doc)
            
            # Build output structure
            output = {
                "file": {
                    "filename": self.file_path.name,
                    "file_path": str(self.file_path),
                    "file_size_bytes": self.file_path.stat().st_size,
                    "extraction_method": "docling_phase1to3",
                    "extraction_timestamp": datetime.now().isoformat(),
                    "page_count": len(doc.pages) if hasattr(doc, 'pages') else 0,
                    "sha256": self._compute_sha256()
                },
                "documents": [
                    {
                        "document_id": f"DOC_{self.pdf_name}",
                        "filename": self.pdf_name,
                        "text": markdown_text,
                        "text_length": len(markdown_text),
                        "tables": tables,
                        "list_items": list_items,
                        "warnings": self.warnings,
                        "extraction_method": "docling_phase1to3"
                    }
                ]
            }
            
            return output
        
        except Exception as e:
            self.warnings.append(f"Extraction error: {str(e)}")
            return {
                "file": {
                    "filename": self.file_path.name,
                    "extraction_method": "docling_phase1to3",
                    "error": str(e)
                },
                "documents": [],
                "warnings": self.warnings
            }
    
    def _extract_tables(self, doc) -> list:
        """
        Extract tables from document with comprehensive metadata.
        Returns normalized tables in Phase 1-3 format.
        """
        tables = []
        
        if not hasattr(doc, 'tables') or not doc.tables:
            return tables
        
        for i, table in enumerate(doc.tables):
            try:
                if not hasattr(table, 'data'):
                    continue
                
                table_data_obj = table.data
                cells_array, grid, num_rows, num_cols = self._parse_table_structure_from_docling(table_data_obj)
                
                # Get table bbox from provenance
                table_bbox = None
                table_page = None
                if hasattr(table, 'prov') and table.prov:
                    for prov in table.prov:
                        if hasattr(prov, 'bbox'):
                            table_bbox = self._bbox_to_dict(prov.bbox)
                        if hasattr(prov, 'page_no'):
                            table_page = int(prov.page_no)
                
                table_data = {
                    "table_id": f"table_{i}",
                    "index": i,
                    "page": table_page,
                    "row_count": num_rows,
                    "column_count": num_cols,
                    "cells": cells_array,
                    "grid": grid,
                    "bbox": table_bbox,
                    "markdown": str(table),
                    "quality": self._assess_table_quality_v2(cells_array, grid, num_rows, num_cols)
                }
                tables.append(table_data)
            except Exception as e:
                self.warnings.append(f"Error extracting table {i}: {str(e)}")
        
        return tables
    
    def _parse_table_structure_from_docling(self, table_data_obj) -> tuple:
        """
        Parse table from Docling TableData object.
        Returns: (cells_array, grid, num_rows, num_cols)
        """
        cells_array = []
        grid = []
        num_rows = 0
        num_cols = 0
        
        try:
            if not hasattr(table_data_obj, 'table_cells'):
                return [], [], 0, 0
            
            docling_cells = table_data_obj.table_cells
            if not docling_cells:
                return [], [], 0, 0
            
            # First pass: determine grid dimensions
            max_row = 0
            max_col = 0
            
            for docling_cell in docling_cells:
                if hasattr(docling_cell, 'end_row_offset_idx'):
                    max_row = max(max_row, docling_cell.end_row_offset_idx)
                if hasattr(docling_cell, 'end_col_offset_idx'):
                    max_col = max(max_col, docling_cell.end_col_offset_idx)
            
            num_rows = max_row
            num_cols = max_col
            
            # Second pass: convert cells to normalized format
            cell_map = {}  # Map of (row, col) -> cell_id for deduplication
            
            for cell_idx, docling_cell in enumerate(docling_cells):
                cell_id = f"c{cell_idx}"
                
                cell_obj = {
                    "cell_id": cell_id,
                    "row": docling_cell.start_row_offset_idx if hasattr(docling_cell, 'start_row_offset_idx') else 0,
                    "col": docling_cell.start_col_offset_idx if hasattr(docling_cell, 'start_col_offset_idx') else 0,
                    "row_span": docling_cell.row_span if hasattr(docling_cell, 'row_span') else 1,
                    "col_span": docling_cell.col_span if hasattr(docling_cell, 'col_span') else 1,
                    "text": str(docling_cell.text) if hasattr(docling_cell, 'text') else "",
                    "role": self._determine_cell_role(docling_cell),
                    "bbox": self._bbox_to_dict(docling_cell.bbox) if hasattr(docling_cell, 'bbox') else None,
                    "provenance": {"source": "docling"}
                }
                
                cells_array.append(cell_obj)
                
                # Mark all positions this cell occupies
                start_row = cell_obj["row"]
                start_col = cell_obj["col"]
                for r in range(start_row, start_row + cell_obj["row_span"]):
                    for c in range(start_col, start_col + cell_obj["col_span"]):
                        cell_map[(r, c)] = cell_id
            
            # Third pass: build grid
            for row_idx in range(num_rows):
                grid_row = []
                for col_idx in range(num_cols):
                    cell_id = cell_map.get((row_idx, col_idx), None)
                    grid_row.append(cell_id)
                grid.append(grid_row)
        
        except Exception as e:
            self.warnings.append(f"Error parsing table structure: {str(e)}")
        
        return cells_array, grid, num_rows, num_cols
    
    def _determine_cell_role(self, docling_cell) -> str:
        """Determine cell role from Docling attributes."""
        if hasattr(docling_cell, 'column_header') and docling_cell.column_header:
            return "column_header"
        if hasattr(docling_cell, 'row_header') and docling_cell.row_header:
            return "row_header"
        if hasattr(docling_cell, 'row_section') and docling_cell.row_section:
            return "section_header"
        return "body"
    
    def _assess_table_quality_v2(self, cells_array: list, grid: list, num_rows: int, num_cols: int) -> dict:
        """Improved quality assessment for normalized tables."""
        quality = {"status": "complete", "flags": []}
        
        try:
            if len(grid) != num_rows:
                quality["flags"].append("inconsistent_row_count")
                quality["status"] = "needs_review"
            
            if grid and len(grid[0]) != num_cols:
                quality["flags"].append("inconsistent_column_count")
                quality["status"] = "needs_review"
            
            for cell in cells_array:
                if cell["row"] < 0 or cell["row"] >= num_rows:
                    quality["flags"].append("invalid_row_coordinate")
                    quality["status"] = "failed"
                
                if cell["col"] < 0 or cell["col"] >= num_cols:
                    quality["flags"].append("invalid_column_coordinate")
                    quality["status"] = "failed"
                
                if cell["bbox"] is None:
                    quality["flags"].append("missing_cell_bbox")
            
            for row_idx, row_cells in enumerate(grid):
                for col_idx, cell_id in enumerate(row_cells):
                    if cell_id is not None:
                        if not any(c["cell_id"] == cell_id for c in cells_array):
                            quality["flags"].append(f"invalid_grid_reference_{cell_id}")
                            quality["status"] = "failed"
        
        except Exception as e:
            quality["flags"].append(f"quality_assessment_error: {str(e)}")
            quality["status"] = "needs_review"
        
        return quality
    
    def _bbox_to_dict(self, bbox) -> dict:
        """Convert bbox to dict with all measurements."""
        if not bbox:
            return None
        
        return {
            "left": float(bbox.l),
            "top": float(bbox.t),
            "right": float(bbox.r),
            "bottom": float(bbox.b),
            "width": float(bbox.r - bbox.l),
            "height": float(bbox.b - bbox.t)
        }
    
    def _extract_list_items(self, doc) -> list:
        """Extract list items with metadata for hierarchy reconstruction."""
        list_items = []
        
        try:
            if not hasattr(doc, 'texts'):
                return []
            
            texts = list(doc.texts)
            
            for idx, item in enumerate(texts):
                item_type = type(item).__name__
                
                if item_type in ['ListItem', 'TextItem']:
                    item_data = {
                        "index": idx,
                        "type": item_type,
                        "text": str(item.text) if hasattr(item, 'text') else "",
                        "level": item.level if hasattr(item, 'level') else 0,
                        "bbox": self._bbox_to_dict(item.bbox) if hasattr(item, 'bbox') else None
                    }
                    list_items.append(item_data)
        
        except Exception as e:
            self.warnings.append(f"Error extracting list items: {str(e)}")
        
        return list_items
    
    def _compute_sha256(self) -> str:
        """Compute SHA256 hash of file."""
        sha256_hash = hashlib.sha256()
        with open(self.file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    def _save_output(self, result: Dict[str, Any]) -> Path:
        """Save extraction result as JSON."""
        output_dir = Path(__file__).parent.parent.parent / "pdf_extraction_output"
        output_dir.mkdir(parents=True, exist_ok=True)
        
        output_file = output_dir / f"{self.pdf_name}.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result, f, indent=2, ensure_ascii=False)
        
        print(f"[DOCLING] Extraction saved to: {output_file}")
        return output_file
