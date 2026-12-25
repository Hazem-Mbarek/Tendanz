"""Test if PyMuPDF4LLM preserves correct reading order for multi-column pages"""
import pymupdf4llm
from pathlib import Path

pdf_path = r'C:\Users\kills\Downloads\MVP-main\MVP-main\data\knowledge\files\CG4MRH.pdf'

print(f"Extracting: {Path(pdf_path).name}")
print("Using PyMuPDF4LLM to generate Markdown...\n")

md_text = pymupdf4llm.to_markdown(str(pdf_path))

# Show first 2000 characters to see structure
print("=" * 70)
print("FIRST 2000 CHARS OF EXTRACTION:")
print("=" * 70)
print(md_text[:2000])

print("\n" + "=" * 70)
print("CHECKING FOR MULTI-COLUMN ISSUES:")
print("=" * 70)

# Look for signs of incorrect column order
# In multi-column PDFs, wrong order would show:
# - Left column content mixed with right column
# - Random jumps in Y-coordinates
# - Section headers appearing in wrong order

lines = md_text.split('\n')
print(f"\nTotal lines: {len(lines)}")
print(f"\nFirst 20 lines (checking for structure preservation):")
for i, line in enumerate(lines[:20], 1):
    if line.strip():
        print(f"{i:3}: {line[:70]}")

# Check if there are clear section markers
if '##' in md_text or '#' in md_text:
    print("\n✓ Markdown headings detected (good structure preservation)")
else:
    print("\n⚠ No Markdown headings detected (might indicate structure loss)")

# Count content indicators
intro_count = md_text.count('Introduction')
garantie_count = md_text.count('Garantie')
exclusion_count = md_text.count('Exclusion') or md_text.count('exclus')

print(f"\nContent markers found:")
print(f"  'Introduction': {intro_count}")
print(f"  'Garantie': {garantie_count}")
print(f"  'Exclusion/exclus': {exclusion_count}")

# Check if content appears in logical sections
if garantie_count > 0 and exclusion_count > 0:
    garantie_pos = md_text.find('Garantie')
    exclusion_pos = md_text.find('Exclusion') or md_text.find('exclus')
    
    if garantie_pos < exclusion_pos:
        print("\n✓ Sections appear in logical order (Garantie before Exclusion)")
    else:
        print("\n⚠ WARNING: Sections may be in wrong order (Exclusion before Garantie)")
