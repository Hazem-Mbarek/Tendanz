"""
PDF Inspection and Validation Module
Handles PDF validation, metadata extraction, and basic inspection.
"""

import hashlib
import json
from pathlib import Path
from datetime import datetime
import PyPDF2
from typing import Dict, Any, Optional, Tuple


class PDFInspector:
    """Validates and inspects PDF files."""
    
    def __init__(self, file_path: Path):
        self.file_path = file_path
        self.validation_errors: list = []
        self.warnings: list = []
    
    def validate_pdf(self) -> Tuple[bool, str]:
        """
        Validate that the file is a readable PDF.
        Returns: (is_valid, error_message)
        """
        # Check file exists
        if not self.file_path.exists():
            return False, "File does not exist"
        
        # Check file size (not empty)
        file_size = self.file_path.stat().st_size
        if file_size == 0:
            return False, "File is empty"
        
        # Check if readable as PDF
        try:
            with open(self.file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                
                # Check if encrypted
                if reader.is_encrypted:
                    return False, "PDF is encrypted"
                
                # Check if has pages
                num_pages = len(reader.pages)
                if num_pages == 0:
                    return False, "PDF has no pages"
                
                # Try to access first page to verify integrity
                try:
                    _ = reader.pages[0]
                except Exception as e:
                    return False, f"PDF is corrupted or unreadable: {str(e)}"
                
            return True, ""
        
        except Exception as e:
            return False, f"Failed to read PDF: {str(e)}"
    
    def compute_sha256(self) -> str:
        """Compute SHA-256 hash of the PDF file."""
        sha256_hash = hashlib.sha256()
        with open(self.file_path, "rb") as f:
            for byte_block in iter(lambda: f.read(4096), b""):
                sha256_hash.update(byte_block)
        return sha256_hash.hexdigest()
    
    def extract_metadata(self) -> Dict[str, Any]:
        """Extract PDF metadata and basic information."""
        metadata = {
            "filename": self.file_path.name,
            "file_size_bytes": self.file_path.stat().st_size,
            "upload_timestamp": datetime.now().isoformat(),
            "sha256": self.compute_sha256(),
            "page_count": 0,
            "pdf_metadata": {},
            "is_encrypted": False,
            "is_empty": False
        }
        
        try:
            with open(self.file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                
                metadata["page_count"] = len(reader.pages)
                metadata["is_encrypted"] = reader.is_encrypted
                
                # Extract document info if available
                if reader.metadata:
                    metadata["pdf_metadata"] = {
                        "title": reader.metadata.get("/Title", ""),
                        "author": reader.metadata.get("/Author", ""),
                        "subject": reader.metadata.get("/Subject", ""),
                        "creator": reader.metadata.get("/Creator", ""),
                        "producer": reader.metadata.get("/Producer", ""),
                        "creation_date": str(reader.metadata.get("/CreationDate", "")),
                        "modification_date": str(reader.metadata.get("/ModDate", ""))
                    }
        
        except Exception as e:
            self.warnings.append(f"Could not extract full metadata: {str(e)}")
        
        return metadata
    
    def inspect_pages(self) -> Dict[str, Any]:
        """Inspect page-level characteristics."""
        page_info = {
            "total_pages": 0,
            "pages": [],
            "has_toc": False,
            "extraction_method_heuristic": "unknown"
        }
        
        try:
            with open(self.file_path, 'rb') as f:
                reader = PyPDF2.PdfReader(f)
                page_info["total_pages"] = len(reader.pages)
                
                # Check for TOC
                if reader.outline:
                    page_info["has_toc"] = True
                
                # Inspect first few pages for characteristics
                pages_to_inspect = min(5, len(reader.pages))
                for i in range(pages_to_inspect):
                    page = reader.pages[i]
                    page_data = {
                        "page_number": i + 1,
                        "has_text": False,
                        "has_images": False,
                        "text_length": 0
                    }
                    
                    try:
                        text = page.extract_text() or ""
                        page_data["text_length"] = len(text)
                        page_data["has_text"] = len(text) > 50
                        
                        # Check for images
                        if "/XObject" in page["/Resources"]:
                            page_data["has_images"] = True
                    
                    except Exception as e:
                        self.warnings.append(f"Could not inspect page {i+1}: {str(e)}")
                    
                    page_info["pages"].append(page_data)
        
        except Exception as e:
            self.warnings.append(f"Could not inspect pages: {str(e)}")
        
        return page_info


def validate_and_inspect(file_path: Path) -> Tuple[bool, Dict[str, Any]]:
    """
    Main function: validate PDF and return metadata.
    Returns: (success, result_dict)
    """
    inspector = PDFInspector(file_path)
    
    # Validate first
    is_valid, error_msg = inspector.validate_pdf()
    
    result = {
        "valid": is_valid,
        "error": error_msg if error_msg else None,
        "warnings": inspector.warnings
    }
    
    if is_valid:
        result["metadata"] = inspector.extract_metadata()
        result["page_info"] = inspector.inspect_pages()
    
    return is_valid, result
