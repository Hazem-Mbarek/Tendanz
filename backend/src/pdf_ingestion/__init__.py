"""
PDF Ingestion Pipeline Module
Automatic PDF extraction, classification and structuring.
"""

from .pipeline import process_pdf, PDFIngestionPipeline
from .pdf_inspection import validate_and_inspect, PDFInspector
from .classification import classify_document, DocumentClassifier
from .parser import extract_text, PDFParser
from .tables import extract_tables_from_pdf, TableExtractor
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
    'TableExtractor',
    'detect_structure',
    'StructureDetector'
]
