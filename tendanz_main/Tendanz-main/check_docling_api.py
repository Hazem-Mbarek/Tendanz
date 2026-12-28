"""Check Docling API structure"""
from docling.document_converter import DocumentConverter

converter = DocumentConverter()
result = converter.convert("data/knowledge/CG3auto.pdf")

doc = result.document

# Try iterate_items
print(f"Trying to iterate doc.iterate_items():")
items = list(doc.iterate_items())
print(f"Total items: {len(items)}")

if items:
    item = items[0]
    print(f"\nFirst item: {item}")
    print(f"Type: {type(item)}")
    print(f"Length: {len(item)}")
    
    if isinstance(item, tuple):
        for idx, part in enumerate(item):
            print(f"  Part {idx}: {type(part).__name__} = {str(part)[:60]}")
            if hasattr(part, 'text'):
                print(f"    -> text: {part.text[:40]}")
            if hasattr(part, 'prov'):
                print(f"    -> has prov")



