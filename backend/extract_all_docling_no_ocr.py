#!/usr/bin/env python3
"""
Extract all test PDFs using Docling with OCR DISABLED and save to pdf_extraction_output folder.
This generates output for comparison with OCR mode.
"""

from pathlib import Path
import sys
import hashlib
import json
from datetime import datetime

# Add backend src to path
sys.path.insert(0, str(Path(__file__).parent / "src"))

# Import Docling with explicit pipeline control
from docling.document_converter import DocumentConverter
from docling.datamodel.accelerator_options import AcceleratorDevice, AcceleratorOptions
from docling.datamodel.pipeline_options import ThreadedPdfPipelineOptions
from docling.datamodel.base_models import InputFormat
from docling.document_converter import PdfFormatOption
from docling.pipeline.standard_pdf_pipeline import StandardPdfPipeline


def detect_gpu():
    """Detect if CUDA/GPU is available."""
    try:
        import torch
        if torch.cuda.is_available():
            device_name = torch.cuda.get_device_name(0)
            cuda_version = torch.version.cuda
            print(f"[GPU] CUDA detected: {device_name} (CUDA {cuda_version})")
            return AcceleratorDevice.CUDA
    except ImportError:
        pass
    except Exception as e:
        print(f"[GPU] Error detecting CUDA: {e}")
    
    print(f"[GPU] Using CPU")
    return AcceleratorDevice.CPU


def create_converter_no_ocr():
    """Create DocumentConverter without OCR (StandardPdfPipeline)."""
    device = detect_gpu()
    
    accelerator_options = AcceleratorOptions(device=device)
    
    pipeline_options = ThreadedPdfPipelineOptions(
        accelerator_options=accelerator_options,
        layout_batch_size=64 if device == AcceleratorDevice.CUDA else 4,
        table_batch_size=4,
    )
    
    # Use StandardPdfPipeline (no OCR)
    converter = DocumentConverter(
        format_options={
            InputFormat.PDF: PdfFormatOption(
                pipeline_cls=StandardPdfPipeline,
                pipeline_options=pipeline_options,
            )
        }
    )
    
    return converter


def extract_pdf(pdf_path: Path, output_dir: Path) -> bool:
    """Extract single PDF with Docling (no OCR) and save output."""
    
    print(f"  Extracting with StandardPdfPipeline (no OCR)...", end="", flush=True)
    
    try:
        # Create converter without OCR
        converter = create_converter_no_ocr()
        
        # Convert PDF
        result = converter.convert(pdf_path)
        doc = result.document
        
        # Extract text
        text_length = sum(len(item.text) for item in doc.iterate_items() 
                         if hasattr(item, 'text') and item.text)
        
        # Count tables
        table_count = sum(1 for item, _ in doc.iterate_items() 
                         if str(getattr(item, 'label', '')).lower() == 'table')
        
        # Prepare output structure (matching backend format)
        output = {
            "schema_version": "1.0",
            "file": {
                "filename": pdf_path.name,
                "file_size_bytes": pdf_path.stat().st_size,
                "upload_timestamp": datetime.now().isoformat(),
                "sha256": compute_sha256(pdf_path),
                "page_count": len(doc.pages),
                "is_encrypted": False,
                "is_empty": False,
                "file_id": pdf_path.stem,
                "extraction_mode": "no_ocr"
            },
            "processing": {
                "parser": "docling",
                "extraction_method": "docling_no_ocr",
                "pipeline": "StandardPdfPipeline",
                "text_length": text_length,
                "timestamp": datetime.now().isoformat()
            },
            "documents": [
                {
                    "document_id": f"DOC_{hashlib.md5(pdf_path.name.encode()).hexdigest()[:8].upper()}",
                    "parent_file_id": pdf_path.stem,
                    "source_pdf_pages": list(range(1, len(doc.pages) + 1)),
                    "extraction_timestamp": datetime.now().isoformat(),
                    "table_count": table_count,
                    "element_count": len(list(doc.iterate_items())),
                }
            ]
        }
        
        # Save output
        output_dir.mkdir(parents=True, exist_ok=True)
        output_file = output_dir / f"{pdf_path.stem}_no_ocr.json"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(output, f, indent=2, ensure_ascii=False)
        
        size_kb = output_file.stat().st_size / 1024
        print(f" OK | {text_length:7,} chars | {table_count:2} tables | {size_kb:7.1f} KB")
        
        return True
        
    except Exception as e:
        print(f" ERROR: {str(e)[:60]}")
        import traceback
        traceback.print_exc()
        return False


def compute_sha256(file_path: Path) -> str:
    """Compute SHA-256 of file."""
    sha256_hash = hashlib.sha256()
    with open(file_path, "rb") as f:
        for byte_block in iter(lambda: f.read(4096), b""):
            sha256_hash.update(byte_block)
    return sha256_hash.hexdigest()


def main():
    # Paths
    data_dir = Path(__file__).parent.parent / "data/knowledge/files"
    output_dir = Path(__file__).parent / "pdf_extraction_output"
    
    test_pdfs = [
        "CG3auto.pdf",  # Focus on auto file
    ]
    
    print("\n" + "=" * 80)
    print("EXTRACTING PDFs WITH DOCLING (OCR DISABLED)")
    print("=" * 80)
    print(f"Mode: StandardPdfPipeline (no OCR)")
    print(f"Output: {output_dir}")
    
    results = []
    
    for pdf_name in test_pdfs:
        pdf_path = data_dir / pdf_name
        
        if not pdf_path.exists():
            print(f"\n{pdf_name:20} NOT FOUND at {pdf_path}")
            continue
        
        print(f"\n{pdf_name:20} ", end="", flush=True)
        
        success = extract_pdf(pdf_path, output_dir)
        results.append((pdf_name, success))
    
    # Summary
    print("\n" + "=" * 80)
    print("SUMMARY")
    print("=" * 80)
    
    successful = sum(1 for _, success in results if success)
    
    print(f"\nSuccessful: {successful}/{len(results)}")
    
    # List all files in output dir for comparison
    print("\nOutput files for comparison:")
    for f in sorted(output_dir.glob("*.json")):
        size_kb = f.stat().st_size / 1024
        mode = "no_ocr" if "no_ocr" in f.name else "with_ocr"
        print(f"  {f.name:30} ({size_kb:7.1f} KB) [{mode}]")
    
    print(f"\nAll outputs in: {output_dir}")
    print("\nTo compare:")
    print(f"  diff CG3auto.json CG3auto_no_ocr.json")


if __name__ == "__main__":
    main()
