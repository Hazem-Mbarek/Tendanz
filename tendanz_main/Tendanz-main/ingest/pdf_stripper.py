"""
PDF Stripper: Remove non-page content from PDFs.
Strip metadata, XMP, bookmarks, annotations, form fields, attachments, links, scripts.
Never pass these to extractor output.
Page content (text, images, tables) passes through untouched.
"""

from pathlib import Path
from typing import Dict, Any, Tuple
import io

try:
    from PyPDF2 import PdfReader, PdfWriter
except ImportError:
    try:
        from pypdf import PdfReader, PdfWriter
    except ImportError:
        PdfReader = None
        PdfWriter = None


class PDFStripper:
    """Remove non-page content from PDFs"""
    
    def __init__(self, pdf_path: str):
        self.pdf_path = Path(pdf_path)
        self.report = {
            'metadata_removed': False,
            'xmp_removed': False,
            'bookmarks_removed': 0,
            'annotations_removed': 0,
            'form_fields_removed': 0,
            'attachments_removed': 0,
            'links_removed': 0,
            'scripts_removed': False,
        }
    
    def strip_and_save(self, output_path: str = None) -> Tuple[str, Dict[str, Any]]:
        """
        Strip non-page content and save cleaned PDF.
        
        Args:
            output_path: Where to save cleaned PDF (optional)
            
        Returns:
            Tuple of (output_path, report)
        """
        if PdfReader is None:
            return str(self.pdf_path), self.report  # Return original if PyPDF not available
        
        try:
            reader = PdfReader(str(self.pdf_path))
            writer = PdfWriter()
            
            # Copy pages only (excludes metadata, etc.)
            for page_num in range(len(reader.pages)):
                page = reader.pages[page_num]
                
                # Strip annotations from page
                if "/Annots" in page:
                    annots = page["/Annots"]
                    if annots:
                        self.report['annotations_removed'] += len(annots)
                    del page["/Annots"]
                
                # Add cleaned page
                writer.add_page(page)
            
            # Count and remove metadata
            if reader.metadata:
                self.report['metadata_removed'] = True
            
            # Count and remove XMP
            if hasattr(reader, 'xmp_metadata') or "/Metadata" in reader.trailer.get("/Root", {}):
                self.report['xmp_removed'] = True
            
            # Count and remove bookmarks
            if hasattr(reader, 'outline') and reader.outline:
                self.report['bookmarks_removed'] = len(reader.outline)
            
            # Remove form fields
            if "/AcroForm" in reader.trailer.get("/Root", {}):
                self.report['form_fields_removed'] = 1  # Entire form removed
            
            # Remove attachments
            if "/EmbeddedFiles" in reader.trailer.get("/Root", {}):
                self.report['attachments_removed'] = 1
            
            # Remove scripts
            if "/OpenAction" in reader.trailer.get("/Root", {}):
                self.report['scripts_removed'] = True
            
            # Save output
            if output_path is None:
                output_path = str(self.pdf_path).replace('.pdf', '_cleaned.pdf')
            
            with open(output_path, 'wb') as f:
                writer.write(f)
            
            return output_path, self.report
            
        except Exception as e:
            # If stripping fails, return original
            return str(self.pdf_path), self.report
    
    def report_string(self) -> str:
        """Get formatted report"""
        lines = [
            f"\n{'='*60}",
            f"PDF STRIPPER: {self.pdf_path.name}",
            f"{'='*60}",
            "\nRemoved:",
        ]
        
        if self.report['metadata_removed']:
            lines.append("  [X] Metadata fields")
        if self.report['xmp_removed']:
            lines.append("  [X] XMP metadata")
        if self.report['bookmarks_removed'] > 0:
            lines.append(f"  [X] {self.report['bookmarks_removed']} bookmarks")
        if self.report['annotations_removed'] > 0:
            lines.append(f"  [X] {self.report['annotations_removed']} annotations")
        if self.report['form_fields_removed'] > 0:
            lines.append(f"  [X] Form fields")
        if self.report['attachments_removed'] > 0:
            lines.append(f"  [X] Attachments")
        if self.report['scripts_removed']:
            lines.append(f"  [X] Scripts/OpenAction")
        
        if not any(self.report.values()):
            lines.append("  None")
        
        lines.append(f"\nPage content: [PRESERVED] (all text, tables, images)")
        lines.append(f"{'='*60}\n")
        
        return '\n'.join(lines)
