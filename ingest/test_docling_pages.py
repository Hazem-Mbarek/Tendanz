from docling.document_converter import DocumentConverter
from docling.datamodel.pipeline_options import PdfPipelineOptions
from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline

pdf_path = r"..\data\knowledge\files\CG4MRH.pdf"

converter = DocumentConverter(
    format_options={"pdf": PdfPipelineOptions(pipeline_cls=StandardPdfPipeline)}
)

doc = converter.convert(pdf_path)

# Check pages
pages = set()
for elem in doc.document.iter_all():
    if hasattr(elem, 'page') and elem.page:
        pages.add(elem.page)

pages = sorted(pages)
print(f"Docling direct extraction:")
print(f"  Pages extracted: {len(pages)}")
print(f"  Page range: {pages[0]} - {pages[-1]}")
print(f"  Pages 1-64: {sum(1 for p in pages if 1 <= p <= 64)}")
print(f"  Pages 65+: {sum(1 for p in pages if p >= 65)}")
print(f"  First 20 pages: {pages[:20]}")
