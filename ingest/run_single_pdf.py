"""
Run pipeline on a single PDF.
Used by TypeScript backend to chunk uploaded file.
Integrates with the new run_full_pipeline for exact Tendanz logic.
"""

import sys
import os
from pathlib import Path

# Get PDF path from command line
if len(sys.argv) < 2:
    print("Usage: python run_single_pdf.py <pdf_path> [product_type]")
    sys.exit(1)

pdf_path = sys.argv[1]
product_type = sys.argv[2] if len(sys.argv) > 2 else "unknown"

# Setup path
sys.path.insert(0, str(Path(__file__).parent))

# Suppress verbose logging
import logging
logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('tensorflow').setLevel(logging.ERROR)
logging.getLogger('transformers').setLevel(logging.ERROR)

from run_full_pipeline import run_full_pipeline


def main():
    pdf_path_obj = Path(pdf_path)
    pdf_name = pdf_path_obj.name
    
    print("=" * 80)
    print(f"RUNNING FULL PIPELINE: {pdf_name}")
    print("=" * 80)
    print()
    
    try:
        success, chunks, stats = run_full_pipeline(
            pdf_path=pdf_path,
            output_dir=None,  # Uses default: data/chunks
            config_path=None,  # Uses default config
            pipeline_root=None  # Uses default: pipeline/
        )
        
        if success:
            print()
            print("=" * 80)
            print("PIPELINE RESULT")
            print("=" * 80)
            print(f"Success: {success}")
            print(f"Chunks: {stats['chunk_count']}")
            print(f"Median tokens: {stats['median_tokens']}")
            print(f"Avg tokens: {stats['avg_tokens']}")
            print(f"Under 100: {stats['under_100']}")
            print(f"Over 800: {stats['over_800']}")
            print()
        else:
            print()
            print("=" * 80)
            print("PIPELINE FAILED")
            print("=" * 80)
            sys.exit(1)
        
    except Exception as e:
        print(f"ERROR: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)

if __name__ == "__main__":
    main()
