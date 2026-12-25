"""
PDF Ingestion Pipeline Module
Automatic PDF extraction, classification and structuring.

Phase 1-3: Docling-based extraction with structured table support.
"""

from .pipeline import process_pdf, PDFIngestionPipeline
from .pdf_inspection import validate_and_inspect, PDFInspector
from .classification import classify_document, DocumentClassifier
from .parser import extract_text, PDFParser
from .tables import extract_tables_from_pdf
from .docling_extractor import DoclingExtractor
from .structure import detect_structure, StructureDetector

__all__ = [
    'process_pdf',
    'PDFIngestionPipeline',
    'validate_and_inspect',
    'PDFInspector',
    'classify_document',
    'DocumentClassifier',
    'extract_text',
    'PDFParser',
    'extract_tables_from_pdf',
    'DoclingExtractor',
    'detect_structure',
    'StructureDetector'
]
