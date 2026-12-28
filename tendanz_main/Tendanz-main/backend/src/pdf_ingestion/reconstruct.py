"""
PDF Reconstruction from JSON
Rebuilds document from extracted JSON for verification and comparison.
"""

import json
from pathlib import Path
from typing import Dict, Any


class PDFReconstructor:
    """Reconstructs readable document from JSON extraction."""
    
    def __init__(self, json_data: Dict[str, Any]):
        self.data = json_data
        self.document = self.data["documents"][0] if self.data.get("documents") else {}
    
    def to_html(self) -> str:
        """Generate HTML document from extraction."""
        html = []
        
        # Header
        html.append("<!DOCTYPE html>")
        html.append("<html>")
        html.append("<head>")
        html.append("<meta charset='utf-8'>")
        html.append("<title>PDF Reconstruction</title>")
        html.append("<style>")
        html.append(self._get_css())
        html.append("</style>")
        html.append("</head>")
        html.append("<body>")
        
        # Title and metadata
        html.append(self._build_header())
        
        # Classification info
        html.append(self._build_classification())
        
        # Main content
        html.append("<div class='content'>")
        
        # Add raw text (main content)
        if self.document.get("raw_text"):
            html.append("<h2>Document Content</h2>")
            html.append(self._escape_html(self.document["raw_text"]))
        
        # Add sections with structure
        if self.document.get("sections"):
            html.append("<h2>Document Structure</h2>")
            html.append(self._build_sections())
        
        # Add tables
        if self.document.get("tables"):
            html.append("<h2>Extracted Tables</h2>")
            html.append(self._build_tables())
        
        # Add headings index
        if self.document.get("headings"):
            html.append("<h2>Heading Index</h2>")
            html.append(self._build_headings_index())
        
        html.append("</div>")
        html.append("</body>")
        html.append("</html>")
        
        return "\n".join(html)
    
    def to_markdown(self) -> str:
        """Generate Markdown document from extraction."""
        md = []
        
        # Title
        md.append(f"# PDF Reconstruction - {self.document.get('title', 'Document')}")
        md.append("")
        
        # Metadata
        md.append("## Extraction Metadata")
        md.append("")
        md.append(f"- **Document ID**: {self.document.get('document_id')}")
        md.append(f"- **Product**: {self.document.get('product', {}).get('value')} ({self.document.get('product', {}).get('confidence')})")
        md.append(f"- **Type**: {self.document.get('document_type', {}).get('value')} ({self.document.get('document_type', {}).get('confidence')})")
        md.append(f"- **Responsible**: {self.document.get('responsible_status')}")
        md.append(f"- **Text Length**: {self.document.get('text_length')} characters")
        md.append(f"- **Headings**: {len(self.document.get('headings', []))}")
        md.append(f"- **Sections**: {len(self.document.get('sections', []))}")
        md.append(f"- **Tables**: {self.document.get('table_count', 0)}")
        md.append("")
        
        # Raw text
        if self.document.get("raw_text"):
            md.append("## Document Content")
            md.append("")
            md.append(self.document["raw_text"])
            md.append("")
        
        # Tables
        if self.document.get("tables"):
            md.append("## Extracted Tables")
            md.append("")
            for idx, table in enumerate(self.document["tables"], 1):
                md.append(f"### Table {idx} (Page {table.get('pdf_page')})")
                md.append("")
                
                # Headers
                headers = table.get("headers", [])
                if headers:
                    md.append("| " + " | ".join(headers) + " |")
                    md.append("|" + "|".join(["---"] * len(headers)) + "|")
                
                # Rows
                for row in table.get("rows", []):
                    md.append("| " + " | ".join(str(cell) for cell in row) + " |")
                
                md.append("")
        
        # Headings index
        if self.document.get("headings"):
            md.append("## Heading Index")
            md.append("")
            for heading in self.document["headings"][:50]:  # Show first 50
                level = heading.get("level", 0)
                indent = "  " * (level - 1)
                md.append(f"{indent}* {heading.get('text', '')}")
            
            if len(self.document["headings"]) > 50:
                md.append(f"\n... and {len(self.document['headings']) - 50} more headings")
        
        return "\n".join(md)
    
    def to_text(self) -> str:
        """Generate plain text document from extraction."""
        text = []
        
        # Header
        text.append("=" * 80)
        text.append(f"PDF RECONSTRUCTION - {self.document.get('title', 'Document')}")
        text.append("=" * 80)
        text.append("")
        
        # Metadata
        text.append("EXTRACTION METADATA")
        text.append("-" * 80)
        text.append(f"Document ID: {self.document.get('document_id')}")
        text.append(f"Product: {self.document.get('product', {}).get('value')} ({self.document.get('product', {}).get('confidence')})")
        text.append(f"Type: {self.document.get('document_type', {}).get('value')} ({self.document.get('document_type', {}).get('confidence')})")
        text.append(f"Responsible: {self.document.get('responsible_status')}")
        text.append(f"Text Length: {self.document.get('text_length')} characters")
        text.append(f"Headings: {len(self.document.get('headings', []))}")
        text.append(f"Sections: {len(self.document.get('sections', []))}")
        text.append(f"Tables: {self.document.get('table_count', 0)}")
        text.append("")
        
        # Raw text
        if self.document.get("raw_text"):
            text.append("DOCUMENT CONTENT")
            text.append("-" * 80)
            text.append(self.document["raw_text"][:5000])  # First 5000 chars
            if len(self.document.get("raw_text", "")) > 5000:
                text.append(f"\n... [Content truncated, {len(self.document['raw_text']) - 5000} more characters] ...\n")
        
        # Tables summary
        if self.document.get("tables"):
            text.append("")
            text.append("TABLES EXTRACTED")
            text.append("-" * 80)
            for idx, table in enumerate(self.document["tables"][:5], 1):  # Show first 5 tables
                text.append(f"\nTable {idx} (Page {table.get('pdf_page')})")
                text.append(f"  Columns: {table.get('column_count')} | Rows: {table.get('row_count')}")
                text.append(f"  Headers: {', '.join(str(h)[:50] for h in table.get('headers', []))}")
            
            if len(self.document.get("tables", [])) > 5:
                text.append(f"\n... and {len(self.document['tables']) - 5} more tables ...\n")
        
        # Headings
        if self.document.get("headings"):
            text.append("")
            text.append("HEADING INDEX (First 30)")
            text.append("-" * 80)
            for heading in self.document["headings"][:30]:
                level = heading.get("level", 0)
                indent = "  " * (level - 1)
                text.append(f"{indent}[L{level}] {heading.get('text', '')}")
        
        return "\n".join(text)
    
    def _get_css(self) -> str:
        """Generate CSS for HTML output."""
        return """
        body {
            font-family: Arial, sans-serif;
            line-height: 1.6;
            margin: 20px;
            background-color: #f5f5f5;
        }
        .header {
            background-color: #2c3e50;
            color: white;
            padding: 20px;
            border-radius: 5px;
            margin-bottom: 20px;
        }
        .metadata {
            background-color: #ecf0f1;
            padding: 15px;
            border-left: 4px solid #3498db;
            margin-bottom: 20px;
            border-radius: 3px;
        }
        .metadata h3 {
            margin-top: 0;
            color: #2c3e50;
        }
        .metadata p {
            margin: 5px 0;
        }
        .content {
            background-color: white;
            padding: 20px;
            border-radius: 5px;
            box-shadow: 0 2px 4px rgba(0,0,0,0.1);
        }
        h1, h2, h3 {
            color: #2c3e50;
            border-bottom: 2px solid #3498db;
            padding-bottom: 10px;
        }
        table {
            width: 100%;
            border-collapse: collapse;
            margin: 15px 0;
        }
        th, td {
            border: 1px solid #bdc3c7;
            padding: 10px;
            text-align: left;
        }
        th {
            background-color: #34495e;
            color: white;
        }
        tr:nth-child(even) {
            background-color: #f9f9f9;
        }
        .heading-index {
            margin-left: 20px;
            font-size: 0.9em;
            color: #555;
        }
        """
    
    def _build_header(self) -> str:
        """Build HTML header section."""
        html = []
        html.append('<div class="header">')
        html.append(f'<h1>{self._escape_html(self.document.get("title", "Document"))}</h1>')
        html.append(f'<p>Document ID: {self.document.get("document_id")}</p>')
        html.append(f'<p>Pages: {len(self.document.get("source_pdf_pages", []))}</p>')
        html.append('</div>')
        return "\n".join(html)
    
    def _build_classification(self) -> str:
        """Build classification section."""
        html = []
        html.append('<div class="metadata">')
        html.append('<h3>Classification</h3>')
        
        product = self.document.get("product", {})
        doc_type = self.document.get("document_type", {})
        
        html.append(f'<p><strong>Product:</strong> {product.get("value")} ({product.get("confidence")})</p>')
        html.append(f'<p><strong>Type:</strong> {doc_type.get("value")} ({doc_type.get("confidence")})</p>')
        html.append(f'<p><strong>Responsible:</strong> {self.document.get("responsible_status")}</p>')
        html.append(f'<p><strong>Text Length:</strong> {self.document.get("text_length"):,} characters</p>')
        html.append(f'<p><strong>Headings:</strong> {len(self.document.get("headings", []))}</p>')
        html.append(f'<p><strong>Sections:</strong> {len(self.document.get("sections", []))}</p>')
        html.append(f'<p><strong>Tables:</strong> {self.document.get("table_count", 0)}</p>')
        
        html.append('</div>')
        return "\n".join(html)
    
    def _build_sections(self) -> str:
        """Build sections tree."""
        html = []
        html.append('<div class="heading-index">')
        
        for section in self.document.get("sections", [])[:10]:  # Show first 10
            level = section.get("level", 0)
            indent = "&nbsp;" * (level * 2)
            title = self._escape_html(section.get("title", ""))
            subsection_count = len(section.get("subsections", []))
            
            html.append(f'<p>{indent}<strong>[L{level}]</strong> {title}')
            if subsection_count > 0:
                html.append(f' <span style="color:#999;">({subsection_count} subsections)</span>')
            html.append('</p>')
        
        total_sections = len(self.document.get("sections", []))
        if total_sections > 10:
            html.append(f'<p><em>... and {total_sections - 10} more sections</em></p>')
        
        html.append('</div>')
        return "\n".join(html)
    
    def _build_tables(self) -> str:
        """Build tables HTML."""
        html = []
        
        for idx, table in enumerate(self.document.get("tables", [])[:5], 1):  # Show first 5
            html.append(f'<h3>Table {idx} - Page {table.get("pdf_page")}</h3>')
            
            headers = table.get("headers", [])
            rows = table.get("rows", [])
            
            html.append('<table>')
            
            # Header row
            if headers:
                html.append('<tr>')
                for h in headers:
                    html.append(f'<th>{self._escape_html(str(h))}</th>')
                html.append('</tr>')
            
            # Data rows
            for row in rows[:10]:  # Show first 10 rows per table
                html.append('<tr>')
                for cell in row:
                    html.append(f'<td>{self._escape_html(str(cell))}</td>')
                html.append('</tr>')
            
            if len(rows) > 10:
                html.append(f'<tr><td colspan="{len(headers)}" style="text-align:center;color:#999;">... {len(rows) - 10} more rows ...</td></tr>')
            
            html.append('</table>')
        
        total_tables = self.document.get("table_count", 0)
        if total_tables > 5:
            html.append(f'<p><em>... and {total_tables - 5} more tables</em></p>')
        
        return "\n".join(html)
    
    def _build_headings_index(self) -> str:
        """Build headings index."""
        html = []
        html.append('<div class="heading-index">')
        
        for heading in self.document.get("headings", [])[:50]:
            level = heading.get("level", 0)
            indent = "&nbsp;" * ((level - 1) * 2)
            text = self._escape_html(heading.get("text", "")[:100])
            
            html.append(f'<p>{indent}<strong>[L{level}]</strong> {text}</p>')
        
        total_headings = len(self.document.get("headings", []))
        if total_headings > 50:
            html.append(f'<p><em>... and {total_headings - 50} more headings</em></p>')
        
        html.append('</div>')
        return "\n".join(html)
    
    @staticmethod
    def _escape_html(text: str) -> str:
        """Escape HTML special characters."""
        if not text:
            return ""
        return (text
                .replace("&", "&amp;")
                .replace("<", "&lt;")
                .replace(">", "&gt;")
                .replace('"', "&quot;")
                .replace("'", "&#39;"))


def reconstruct_pdf(json_file: Path, output_format: str = "html") -> Path:
    """
    Reconstruct document from JSON extraction.
    
    Args:
        json_file: Path to extraction JSON
        output_format: "html", "markdown", or "text"
    
    Returns:
        Path to reconstructed document
    """
    with open(json_file, 'r', encoding='utf-8') as f:
        data = json.load(f)
    
    reconstructor = PDFReconstructor(data)
    
    if output_format == "html":
        content = reconstructor.to_html()
        ext = ".html"
    elif output_format == "markdown":
        content = reconstructor.to_markdown()
        ext = ".md"
    else:  # text
        content = reconstructor.to_text()
        ext = ".txt"
    
    output_file = json_file.parent / f"{json_file.stem}_reconstruction{ext}"
    
    with open(output_file, 'w', encoding='utf-8') as f:
        f.write(content)
    
    print(f"[ OK ] Reconstruction saved: {output_file}")
    return output_file
