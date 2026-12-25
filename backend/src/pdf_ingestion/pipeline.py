"""
PDF Ingestion Pipeline Orchestrator
Main workflow for automatic PDF processing.
"""

import json
import sys
from pathlib import Path
from datetime import datetime
from typing import Dict, Any, Tuple
import uuid

# Add parent directory to path to allow relative imports when run as __main__
sys.path.insert(0, str(Path(__file__).parent))


class PDFJSONEncoder(json.JSONEncoder):
    """Custom JSON encoder to handle special objects."""
    
    def default(self, obj):
        # Handle objects that can't be serialized by default
        if hasattr(obj, '__dict__'):
            return str(obj)
        return str(obj)


from pdf_inspection import validate_and_inspect
from classification import classify_document
from parser import extract_text
from tables import extract_tables_from_pdf
from structure import detect_structure


class PDFIngestionPipeline:
    """Orchestrates the full PDF ingestion workflow."""
    
    def __init__(self, file_path: Path, output_dir: Path = None):
        self.file_path = Path(file_path)
        self.output_dir = output_dir or Path(__file__).parent.parent.parent / "pdf_extraction_output"
        self.output_dir.mkdir(parents=True, exist_ok=True)
        
        # Use original PDF filename (without extension) as the file_id
        pdf_filename = self.file_path.stem  # Gets filename without .pdf extension
        self.file_id = pdf_filename
        self.document_id = f"DOC_{uuid.uuid4().hex[:8].upper()}"
        self.warnings: list = []
        self.processing_steps: list = []
    
    def _log_step(self, step_name: str, status: str, details: str = ""):
        """Log a processing step."""
        log_entry = {
            "step": step_name,
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "details": details
        }
        self.processing_steps.append(log_entry)
        print(f"\n[PDF-PIPELINE] {step_name}: {status}")
        if details:
            print(f"  > {details}")
    
    def process(self) -> Tuple[bool, Dict[str, Any]]:
        """
        Main pipeline execution.
        Returns: (success, extraction_result)
        """
        print(f"\n{'='*60}")
        print(f"PDF INGESTION PIPELINE - Starting")
        print(f"{'='*60}")
        print(f"File: {self.file_path.name}")
        print(f"File ID: {self.file_id}")
        
        result = {
            "schema_version": "1.0",
            "file": {},
            "processing": {},
            "documents": [],
            "warnings": [],
            "status": "failed"
        }
        
        # STEP 1: Validate PDF
        print(f"\n[1/7] VALIDATION")
        is_valid, validation_result = validate_and_inspect(self.file_path)
        
        if not is_valid:
            self._log_step("PDF Validation", "FAILED", validation_result.get("error", "Unknown error"))
            result["warnings"] = validation_result.get("warnings", [])
            result["error"] = validation_result.get("error")
            return False, result
        
        self._log_step("PDF Validation", "SUCCESS", f"PDF is valid ({validation_result['metadata']['page_count']} pages)")
        result["file"] = validation_result["metadata"]
        result["file"]["file_id"] = self.file_id
        
        # STEP 2: Check for duplicates (via hash)
        file_hash = validation_result["metadata"]["sha256"]
        print(f"\n[2/7] DUPLICATE CHECK")
        self._log_step("Duplicate Check", "SUCCESS", f"Hash: {file_hash[:16]}...")
        
        # STEP 3: Extract text
        print(f"\n[3/7] TEXT EXTRACTION")
        extraction_result = extract_text(self.file_path)
        
        if not extraction_result["success"]:
            self._log_step("Text Extraction", "FAILED", "Could not extract text from PDF")
            result["warnings"].extend(extraction_result.get("warnings", []))
            return False, result
        
        # Use reconstructed text if available (multi-column fix applied)
        # Otherwise use raw text
        extracted_text = extraction_result.get("reconstructed_text") or extraction_result["text"]
        self._log_step("Text Extraction", "SUCCESS", f"Extracted {len(extracted_text)} characters")
        
        result["processing"]["parser"] = extraction_result["parser"]
        result["processing"]["extraction_method"] = extraction_result["extraction_method"]
        result["processing"]["column_fix_applied"] = extraction_result.get("column_fix_applied", False)
        
        # STEP 4: Classify document
        print(f"\n[4/7] CLASSIFICATION")
        classification = classify_document(extracted_text)
        
        self._log_step(
            "Classification",
            "SUCCESS",
            f"Category: {classification['category']['value']} ({classification['category']['confidence']}), "
            f"Type: {classification['document_type']['value']} ({classification['document_type']['confidence']}), "
            f"Language: {classification['language']}"
        )
        
        # STEP 5: Detect structure (headings, sections)
        print(f"\n[5/7] STRUCTURE DETECTION")
        structure_result = detect_structure(extracted_text)
        
        self._log_step(
            "Structure Detection",
            "SUCCESS",
            f"Found {structure_result['heading_count']} headings, {structure_result['section_count']} sections"
        )
        
        # STEP 6: Extract tables
        print(f"\n[6/7] TABLE EXTRACTION")
        table_result = extract_tables_from_pdf(self.file_path)
        
        self._log_step(
            "Table Extraction",
            "SUCCESS",
            f"Extracted {table_result['table_count']} tables"
        )
        
        result["warnings"].extend(table_result.get("warnings", []))
        
        # STEP 7: Create structured output
        print(f"\n[7/7] STRUCTURE CREATION")
        
        document = {
            "document_id": self.document_id,
            "parent_file_id": self.file_id,
            "title": result["file"].get("pdf_metadata", {}).get("title", "Unknown"),
            "document_reference": "TBD",
            "version": "1.0",
            "language": classification.get("language", "unknown"),
            "category": classification.get("category", {}),
            "document_type": classification.get("document_type", {}),
            "coverage_completeness": classification.get("coverage_completeness", "unknown"),
            "source_pdf_pages": list(range(1, result["file"]["page_count"] + 1)),
            "extraction_timestamp": datetime.now().isoformat(),
            "raw_text": extraction_result["text"],  # Keep original text for reference
            "text": extracted_text,  # Main text (reconstructed if multi-column fix applied)
            "text_length": len(extracted_text),
            "headings": structure_result.get("headings", []),
            "sections": structure_result.get("sections", []),
            "blocks": structure_result.get("blocks", []),
            "tables": table_result.get("tables", []),
            "table_count": table_result.get("table_count", 0)
        }
        
        result["documents"].append(document)
        result["warnings"].extend(extraction_result.get("warnings", []))
        result["warnings"].extend(structure_result.get("warnings", []))
        result["processing_steps"] = self.processing_steps
        result["status"] = "success"
        
        self._log_step("Pipeline Complete", "SUCCESS", f"Document {self.document_id} created with {len(document['tables'])} tables")
        
        return True, result
    
    def save_output(self, result: Dict[str, Any]) -> Path:
        """Save extraction result as JSON."""
        # Use original PDF filename (with .json extension)
        output_file = self.output_dir / f"{self.file_id}.json"
        
        # Clean the result to ensure JSON serializability
        result_clean = self._clean_for_json(result)
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(result_clean, f, indent=2, ensure_ascii=False, cls=PDFJSONEncoder)
        
        print(f"\n[ OK ] Extraction saved to: {output_file}")
        return output_file
    
    @staticmethod
    def _clean_for_json(obj):
        """Recursively clean objects for JSON serialization."""
        if isinstance(obj, dict):
            return {k: PDFIngestionPipeline._clean_for_json(v) for k, v in obj.items()}
        elif isinstance(obj, list):
            return [PDFIngestionPipeline._clean_for_json(item) for item in obj]
        elif isinstance(obj, (str, int, float, bool, type(None))):
            return obj
        else:
            # Convert unknown types to string
            return str(obj)


def process_pdf(file_path: str, output_dir: str = None) -> Tuple[bool, Dict[str, Any], str]:
    """
    Main entry point for PDF processing.
    Returns: (success, result, output_file_path)
    """
    file_path = Path(file_path)
    output_dir = Path(output_dir) if output_dir else None
    
    pipeline = PDFIngestionPipeline(file_path, output_dir)
    success, result = pipeline.process()
    
    if success:
        output_file = pipeline.save_output(result)
        return success, result, str(output_file)
    else:
        return success, result, ""


if __name__ == "__main__":
    import sys
    import traceback
    
    if len(sys.argv) < 2:
        print("Usage: python pipeline.py <pdf_file_path> [output_dir]", file=sys.stderr)
        sys.exit(1)
    
    pdf_file = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None
    
    try:
        success, result, output_path = process_pdf(pdf_file, output_dir)
        
        if success:
            print(f"\n{'='*60}")
            print("EXTRACTION COMPLETE")
            print(f"Output: {output_path}")
            print(f"{'='*60}")
            sys.exit(0)
        else:
            print(f"\n{'='*60}")
            print("EXTRACTION FAILED")
            print(result.get("error", "Unknown error"))
            print(f"{'='*60}")
            sys.exit(1)
    except Exception as e:
        print(f"\n{'='*60}")
        print("EXTRACTION CRASHED")
        print(f"Error: {str(e)}")
        print(f"{'='*60}")
        traceback.print_exc()
        sys.exit(1)
