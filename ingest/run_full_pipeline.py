"""
Full Pipeline: Fresh PDF → Chunks
Runs all stages from scratch: Docling extraction + hierarchy + chunking
Extracted and hierarchy logic copied from Tendanz-main for exact compatibility
"""

import sys
import json
import os
import warnings
from pathlib import Path

# Suppress warnings
warnings.filterwarnings('ignore')
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
os.environ['RAPID_OCR_PROVIDER'] = 'CPUExecutionProvider'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

# Add parent directories to path
backend_path = Path(__file__).parent.parent / "backend" / "src" / "pdf_ingestion"
sys.path.insert(0, str(backend_path))
sys.path.insert(0, str(Path(__file__).parent.parent))

# Import backend modules directly
import pdf_inspection
import parser
import structure

# Import Tendanz chunker pipeline
from chunker_pipeline import run_chunker_pipeline

# Import PDF stripper from Tendanz
sys.path.insert(0, str(Path(__file__).parent.parent / "tendanz_main" / "Tendanz-main" / "ingest"))
try:
    from pdf_stripper import PDFStripper
except ImportError:
    PDFStripper = None


def run_full_pipeline(pdf_path: str, output_dir: str = None, config_path: str = None, pipeline_root: str = None):
    """
    Run full pipeline: Fresh PDF → Chunks
    Saves outputs to:
    - pipeline/2_extraction/ (stage 2 JSON)
    - pipeline/3_hierarchy/ (filtered + hierarchy)
    - pipeline/6_chunks/ (final chunks JSONL)
    """
    pdf_path = Path(pdf_path)
    
    # Determine pipeline root
    if pipeline_root is None:
        pipeline_root = Path(__file__).parent.parent / "pipeline"
    else:
        pipeline_root = Path(pipeline_root)
    
    # Stage directories
    extraction_dir = pipeline_root / "2_extraction" / "outputs"
    hierarchy_dir = pipeline_root / "3_hierarchy" / "outputs"
    chunks_dir = pipeline_root / "6_chunks" / "outputs"
    
    for d in [extraction_dir, hierarchy_dir, chunks_dir]:
        d.mkdir(parents=True, exist_ok=True)
    
    # Determine output directory for chunks (data/chunks)
    if output_dir is None:
        output_dir = Path(__file__).parent.parent / "data" / "chunks"
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*80}")
    print(f"FULL PIPELINE: Fresh PDF to Chunks")
    print(f"{'='*80}\n")
    sys.stdout.flush()
    
    # === STAGE 1: Validate PDF ===
    
    print(f"[Stage 1] PDF Validation")
    sys.stdout.flush()
    try:
        is_valid, validation_result = pdf_inspection.validate_and_inspect(pdf_path)
        if not is_valid:
            print(f"  ERROR: {validation_result.get('error', 'Unknown')}")
            return False, [], {}
        
        page_count = validation_result['metadata']['page_count']
        file_size_mb = validation_result['metadata']['file_size_bytes'] / (1024*1024)
        print(f"  OK: Valid PDF | Pages: {page_count} | Size: {file_size_mb:.2f}MB")
    except Exception as e:
        print(f"  ERROR: {str(e)}")
        return False, [], {}
    
    # === STAGE 1.5: Strip Non-Page Content (Tendanz logic) ===
    
    print(f"[Stage 1.5] Strip Non-Page Content")
    sys.stdout.flush()
    pdf_path_to_use = pdf_path
    if PDFStripper is not None:
        try:
            stripper = PDFStripper(str(pdf_path))
            cleaned_pdf_path, strip_report = stripper.strip_and_save()
            
            # Check if anything was stripped
            if any(strip_report.values()):
                print(f"  OK: Removed non-page content")
                for key, value in strip_report.items():
                    if value:
                        print(f"    - {key}: {value}")
                pdf_path_to_use = Path(cleaned_pdf_path)
            else:
                print(f"  OK: No non-page content found")
        except Exception as e:
            print(f"  WARNING: Could not strip PDF: {str(e)} - using original")
    else:
        print(f"  SKIP: PDFStripper not available")
    
    # === STAGE 2: Extract text + structure (using exact Tendanz logic) ===
    
    print(f"[Stage 2] Docling Extraction + Structure")
    sys.stdout.flush()
    try:
        # Clear cache before extraction to ensure fresh parse
        try:
            from backend.src.pdf_ingestion.parser import cache
            if cache is not None:
                cache.clear()
                print(f"  Cache cleared")
        except:
            pass
        
        # Use parse_pdf from Tendanz's parser module (ocr_enabled=True for better extraction)
        # Use cleaned PDF if stripping succeeded
        parsed_doc = parser.parse_pdf(str(pdf_path_to_use), product="unknown", use_cache=False, ocr_enabled=True)
        
        element_count = len(parsed_doc.get('elements', []))
        print(f"  OK: Extracted {element_count} elements")
        
        # Save stage 2 extraction to pipeline (save full parsed_doc as JSON)
        stem = Path(parsed_doc['source_file']).stem
        extraction_file = extraction_dir / f"{stem}_stage2_structure.json"
        with open(extraction_file, 'w', encoding='utf-8') as f:
            json.dump(parsed_doc, f, indent=2, ensure_ascii=False)
        print(f"  OK: Saved to {extraction_file.name}")
    except Exception as e:
        print(f"  ERROR: {str(e)}")
        return False, [], {}
    
    # === STAGE 3: Build Hierarchy (using exact Tendanz logic) ===
    
    print(f"[Stage 3] Build Hierarchy + Structure")
    sys.stdout.flush()
    try:
        # Use structure_parsed_doc from Tendanz's structure module
        structured_doc, parents = structure.structure_parsed_doc(parsed_doc)
        
        heading_count = len([e for e in structured_doc.get('elements', []) if e.get('is_heading')])
        print(f"  OK: Added hierarchy | {heading_count} headings detected")
        
        # Save hierarchy to pipeline
        hierarchy_file = hierarchy_dir / f"{stem}_filtered.json"
        with open(hierarchy_file, 'w', encoding='utf-8') as f:
            json.dump(structured_doc, f, indent=2, ensure_ascii=False, default=str)
        print(f"  OK: Saved to {hierarchy_file.name}")
    except Exception as e:
        print(f"  ERROR: {str(e)}")
        return False, [], {}
    
    # === STAGES 4-6: Use Tendanz exact chunking pipeline ===
    
    print(f"[Stages 4-6] Tendanz Chunking Pipeline")
    sys.stdout.flush()
    try:
        # Use exact Tendanz pipeline: filter → hierarchy → units → pack → merge → finalize
        # NOTE: Pass structured_doc (which has is_heading, rank, breadcrumb fields)
        final_chunks = run_chunker_pipeline(structured_doc, config_path=None)
        print(f"  OK: Generated {len(final_chunks)} final chunks")
        
        # Save JSONL to both data/chunks/ and pipeline/6_chunks/outputs/
        stem = Path(parsed_doc['source_file']).stem
        
        # Save to data/chunks/
        output_file = output_dir / f"{stem}.jsonl"
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in final_chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        file_size_kb = output_file.stat().st_size / 1024
        print(f"  OK: Saved {len(final_chunks)} chunks to data/chunks/{stem}.jsonl ({file_size_kb:.1f}KB)")
        
        # Also save to pipeline/6_chunks/outputs/
        pipeline_output_file = chunks_dir / f"{stem}.jsonl"
        with open(pipeline_output_file, 'w', encoding='utf-8') as f:
            for chunk in final_chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        print(f"  OK: Saved to pipeline/6_chunks/outputs/{stem}.jsonl")
        
    except Exception as e:
        print(f"  ERROR: {str(e)}")
        import traceback
        traceback.print_exc()
        return False, [], {}
    
    # === Stats ===
    
    print(f"\n{'='*80}")
    print("STATISTICS")
    print(f"{'='*80}")
    
    token_counts = [c.get('token_count', 0) for c in final_chunks]
    median = sorted(token_counts)[len(token_counts)//2] if token_counts else 0
    avg = sum(token_counts) / len(token_counts) if token_counts else 0
    under_100 = len([t for t in token_counts if t < 100])
    over_800 = len([t for t in token_counts if t > 800])
    
    print(f"Total chunks: {len(final_chunks)}")
    print(f"Median tokens: {median:.0f}")
    print(f"Avg tokens: {avg:.0f}")
    print(f"Under 100 tokens: {under_100}")
    print(f"Over 800 tokens: {over_800}")
    print(f"{'='*80}\n")
    
    return True, final_chunks, {
        'chunk_count': len(final_chunks),
        'median_tokens': median,
        'avg_tokens': avg,
        'under_100': under_100,
        'over_800': over_800,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_full_pipeline.py <pdf_path> [output_dir] [config_path] [pipeline_root]")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None
    config_path = sys.argv[3] if len(sys.argv) > 3 else None
    pipeline_root = sys.argv[4] if len(sys.argv) > 4 else None
    
    success, chunks, stats = run_full_pipeline(pdf_path, output_dir, config_path, pipeline_root)
    sys.exit(0 if success else 1)
