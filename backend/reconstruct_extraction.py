#!/usr/bin/env python3
"""
Test script to reconstruct documents from JSON extraction.
"""

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "src"))

from pdf_ingestion.reconstruct import reconstruct_pdf

def main():
    # Find latest extraction JSON
    output_dir = Path(__file__).parent / "pdf_extraction_output"
    
    if not output_dir.exists():
        print("No extraction output directory found")
        return
    
    json_files = list(output_dir.glob("FILE_*.json"))
    if not json_files:
        print("No extraction files found")
        return
    
    latest_json = sorted(json_files, key=lambda x: x.stat().st_mtime)[-1]
    
    print("=" * 70)
    print("PDF RECONSTRUCTION TEST")
    print("=" * 70)
    print(f"\nInput JSON: {latest_json.name}")
    print(f"File size: {latest_json.stat().st_size / 1024:.1f} KB")
    print()
    
    # Generate all formats
    for fmt in ["html", "markdown", "text"]:
        print(f"Generating {fmt.upper()}...")
        output_file = reconstruct_pdf(latest_json, fmt)
        size = output_file.stat().st_size / 1024
        print(f"  Generated: {output_file.name} ({size:.1f} KB)")
    
    print()
    print("=" * 70)
    print("Reconstruction complete!")
    print("Compare generated files with original PDF")
    print("=" * 70)

if __name__ == "__main__":
    main()
