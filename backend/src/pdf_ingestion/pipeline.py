"""
PDF Ingestion Pipeline Orchestrator
Main workflow for automatic PDF processing.
Enhanced with structured logging and progress tracking.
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
from pipeline_logger import PipelineLogger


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
        
        # Initialize logger
        self.logger = PipelineLogger(
            file_name=self.file_path.name,
            verbose=True,
            log_file=None  # Can be set to log file path if needed
        )
    
    def _log_step(self, step_name: str, status: str, details: str = ""):
        """Log a processing step (kept for backward compatibility, delegates to logger)."""
        log_entry = {
            "step": step_name,
            "status": status,
            "timestamp": datetime.now().isoformat(),
            "details": details
        }
        self.processing_steps.append(log_entry)
    
    def process(self) -> Tuple[bool, Dict[str, Any]]:
        """
        Main pipeline execution with enhanced logging.
        Returns: (success, extraction_result)
        """
        # Print banner
        print(f"\n{'='*70}")
        print(f"{'PDF INGESTION PIPELINE':^70}")
        print(f"{'='*70}")
        self.logger.info("PIPELINE", f"Processing: {self.file_path.name}")
        self.logger.info("PIPELINE", f"File ID: {self.file_id}", f"Document ID: {self.document_id}")
        
        result = {
            "schema_version": "1.0",
            "file": {},
            "processing": {},
            "documents": [],
            "warnings": [],
            "status": "failed"
        }
        
        # STEP 1: Validate PDF
        self.logger.step_start(1, "PDF Validation", "Checking file integrity and metadata")
        try:
            is_valid, validation_result = validate_and_inspect(self.file_path)
            
            if not is_valid:
                error_msg = validation_result.get("error", "Unknown error")
                self.logger.step_failed(1, "PDF Validation", error_msg)
                result["warnings"] = validation_result.get("warnings", [])
                result["error"] = error_msg
                return False, result
            
            page_count = validation_result['metadata']['page_count']
            file_size_bytes = validation_result['metadata']['file_size_bytes']
            file_size_mb = file_size_bytes / (1024 * 1024)
            self.logger.step_success(1, "PDF Validation", 
                f"Valid PDF | Pages: {page_count} | Size: {file_size_mb:.1f}MB")
            result["file"] = validation_result["metadata"]
            result["file"]["file_id"] = self.file_id
            
        except Exception as e:
            self.logger.step_failed(1, "PDF Validation", str(e))
            return False, result
        
        # STEP 2: Check for duplicates
        self.logger.step_start(2, "Duplicate Check", "Computing file hash")
        try:
            file_hash = validation_result["metadata"]["sha256"]
            self.logger.step_success(2, "Duplicate Check", f"Hash: {file_hash[:16]}...")
            self.logger.debug("HASH", "Full hash", file_hash)
            
        except Exception as e:
            self.logger.step_warning(2, "Duplicate Check", f"Could not compute hash: {str(e)}")
        
        # STEP 3: Extract text
        self.logger.step_start(3, "Text Extraction", "Using Docling neural extraction")
        try:
            extraction_result = extract_text(self.file_path)
            
            if not extraction_result["success"]:
                error_msg = "Text extraction returned no content"
                self.logger.step_failed(3, "Text Extraction", error_msg)
                result["warnings"].extend(extraction_result.get("warnings", []))
                return False, result
            
            extracted_text = extraction_result.get("reconstructed_text") or extraction_result["text"]
            char_count = len(extracted_text)
            method = extraction_result.get("extraction_method", "unknown")
            warnings = extraction_result.get("warnings", [])
            
            details = f"Extracted: {char_count:,} chars | Method: {method}"
            if warnings:
                for warn in warnings:
                    self.logger.step_warning(3, "Text Extraction", warn)
                details += f" | Warnings: {len(warnings)}"
            
            self.logger.step_success(3, "Text Extraction", details)
            
            result["processing"]["parser"] = extraction_result["parser"]
            result["processing"]["extraction_method"] = method
            result["processing"]["text_length"] = char_count
            
        except Exception as e:
            self.logger.step_failed(3, "Text Extraction", str(e))
            return False, result
        
        # STEP 4: Classify document
        self.logger.step_start(4, "Classification", "Analyzing document category, type, and language")
        try:
            classification = classify_document(extracted_text)
            
            category = classification.get('category', {})
            doc_type = classification.get('document_type', {})
            language = classification.get('language', 'unknown')
            
            details = (f"Category: {category.get('value', 'N/A')} ({category.get('confidence', 'N/A')}) | "
                      f"Type: {doc_type.get('value', 'N/A')} ({doc_type.get('confidence', 'N/A')}) | "
                      f"Language: {language}")
            self.logger.step_success(4, "Classification", details)
            
        except Exception as e:
            self.logger.step_warning(4, "Classification", f"Classification failed: {str(e)}")
            classification = {}
        
        # STEP 5: Detect structure
        self.logger.step_start(5, "Structure Detection", "Finding headings, sections, and blocks")
        try:
            structure_result = detect_structure(extracted_text)
            
            heading_count = structure_result.get('heading_count', 0)
            section_count = structure_result.get('section_count', 0)
            block_count = len(structure_result.get('blocks', []))
            
            details = f"Headings: {heading_count} | Sections: {section_count} | Blocks: {block_count}"
            self.logger.step_success(5, "Structure Detection", details)
            
        except Exception as e:
            self.logger.step_warning(5, "Structure Detection", f"Structure detection failed: {str(e)}")
            structure_result = {}
        
        # STEP 6: Extract tables
        self.logger.step_start(6, "Table Extraction", "Processing tables with structured extraction")
        try:
            table_result = extract_tables_from_pdf(self.file_path)
            
            table_count = table_result.get('table_count', 0)
            method = table_result.get('extraction_method', 'unknown')
            warnings = table_result.get('warnings', [])
            
            details = f"Tables found: {table_count} | Method: {method}"
            if warnings:
                for warn in warnings:
                    self.logger.step_warning(6, "Table Extraction", warn)
                details += f" | Warnings: {len(warnings)}"
            
            self.logger.step_success(6, "Table Extraction", details)
            result["warnings"].extend(warnings)
            
        except Exception as e:
            self.logger.step_warning(6, "Table Extraction", f"Table extraction failed: {str(e)}")
            table_result = {"tables": [], "table_count": 0}
        
        # STEP 7: Create structured output
        self.logger.step_start(7, "Structure Creation", "Building final document object")
        try:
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
                "raw_text": extraction_result["text"],
                "text": extracted_text,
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
            
            self.logger.step_success(7, "Structure Creation",
                f"Document created with {document['table_count']} tables, "
                f"{len(document['headings'])} headings, {len(document['sections'])} sections")
            
        except Exception as e:
            self.logger.step_failed(7, "Structure Creation", str(e))
            return False, result
        
        # Print summary
        print(f"\n{'='*70}")
        self.logger.print_summary()
        print(f"{'='*70}\n")
        
        return True, result
    
    def save_output(self, result: Dict[str, Any]) -> Path:
        """Save extraction result as JSON with enhanced logging."""
        # Use original PDF filename (with .json extension)
        output_file = self.output_dir / f"{self.file_id}.json"
        
        # Clean the result to ensure JSON serializability
        result_clean = self._clean_for_json(result)
        
        try:
            with open(output_file, 'w', encoding='utf-8') as f:
                json.dump(result_clean, f, indent=2, ensure_ascii=False, cls=PDFJSONEncoder)
            
            file_size_kb = output_file.stat().st_size / 1024
            self.logger.success("OUTPUT", f"Saved to {output_file.name}",
                              f"Size: {file_size_kb:.1f}KB")
            
            return output_file
            
        except Exception as e:
            self.logger.error("OUTPUT", f"Failed to save output", str(e))
            raise
    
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
