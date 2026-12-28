#!/usr/bin/env python3
"""
Pipeline Integration for Frontend Upload
Direct integration of run_full_pipeline into chunking workflow.
Called by backend when user uploads PDF via frontend.
Includes embedding stage at the end.
"""

import sys
import os
import json
from pathlib import Path

# Set cache to avoid re-downloading models
os.environ['HF_HOME'] = str(Path.home() / '.cache' / 'huggingface')
os.environ['HF_HUB_OFFLINE'] = '0'

# Get arguments
if len(sys.argv) < 2:
    print(json.dumps({"success": False, "error": "Missing pdf_path argument"}))
    sys.exit(1)

pdf_path = sys.argv[1]
product_type = sys.argv[2] if len(sys.argv) > 2 else "unknown"

# Setup Python path
sys.path.insert(0, str(Path(__file__).parent))

# Suppress verbose logging
import logging
logging.getLogger('docling').setLevel(logging.WARNING)
logging.getLogger('tensorflow').setLevel(logging.ERROR)
logging.getLogger('transformers').setLevel(logging.ERROR)
os.environ['TOKENIZERS_PARALLELISM'] = 'false'
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

# Import the new pipeline
from run_full_pipeline import run_full_pipeline


def run_embedding(chunk_file: Path) -> bool:
    """
    Run embedding on the chunk file inline (not subprocess).
    
    Args:
        chunk_file: Path to JSONL chunk file
    
    Returns:
        True if successful, False otherwise
    """
    try:
        import gc
        gc.collect()
        
        print(json.dumps({
            "status": "embedding",
            "progress": 85,
            "message": "embedding",
            "phase": "embedding"
        }), flush=True)
        
        # Import embedding module
        from embed_chunks import load_chunks, embed_chunks, save_embedded_chunks
        
        # Load and embed inline (avoid subprocess crash)
        chunks = load_chunks(chunk_file)
        embedded_chunks = embed_chunks(chunks)
        
        file_name = chunk_file.stem
        output_dir = Path(__file__).parent.parent / "pipeline" / "7_embeddings" / "outputs"
        output_file = output_dir / f"{file_name}_embedded.jsonl"
        
        save_embedded_chunks(embedded_chunks, output_file)
        
        return True
        
    except Exception as e:
        print(json.dumps({
            "status": "failed",
            "progress": 85,
            "message": "embedding failed",
            "phase": "embedding",
            "error": str(e)
        }), flush=True)
        
        import traceback
        print(traceback.format_exc(), file=sys.stderr, flush=True)
        return False


def main():
    """
    Run the full pipeline for a PDF uploaded via frontend.
    Output JSON status messages for backend tracking.
    """
    
    pdf_path_obj = Path(pdf_path)
    
    if not pdf_path_obj.exists():
        print(json.dumps({
            "success": False,
            "error": f"PDF not found: {pdf_path}",
            "status": "failed"
        }))
        sys.exit(1)
    
    pdf_name = pdf_path_obj.name
    
    # Stage 1: Extraction Phase
    print(json.dumps({
        "status": "extracting",
        "progress": 10,
        "message": "extraction",
        "phase": "extraction"
    }), flush=True)
    
    try:
        success, chunks, stats = run_full_pipeline(
            pdf_path=pdf_path,
            output_dir=None,  # Uses default: data/chunks
            config_path=None,  # Uses default config
            pipeline_root=None  # Uses default: pipeline/
        )
        
        if success:
            # Find the chunk file that was just created
            pdf_stem = pdf_path_obj.stem
            chunk_file = Path(__file__).parent.parent / "pipeline" / "6_chunks" / "outputs" / f"{pdf_stem}.jsonl"
            
            if chunk_file.exists():
                # Clear memory before embedding stage
                import gc
                gc.collect()
                
                # Run embedding stage
                embedding_success = run_embedding(chunk_file)
                
                if embedding_success:
                    # Stage completion
                    print(json.dumps({
                        "status": "complete",
                        "progress": 100,
                        "message": "complete",
                        "phase": "embedding",
                        "stats": {
                            "chunk_count": stats['chunk_count'],
                            "median_tokens": stats['median_tokens'],
                            "avg_tokens": stats['avg_tokens'],
                            "under_100": stats['under_100'],
                            "over_800": stats['over_800'],
                            "embedding_model": "BAAI/bge-m3"
                        }
                    }), flush=True)
                    
                    sys.exit(0)
                else:
                    # Embedding failed but chunking succeeded
                    print(json.dumps({
                        "status": "failed",
                        "progress": 85,
                        "message": "embedding failed",
                        "phase": "embedding"
                    }), flush=True)
                    
                    sys.exit(1)
            else:
                print(json.dumps({
                    "status": "failed",
                    "progress": 75,
                    "message": "chunk file not found",
                    "phase": "chunking"
                }), flush=True)
                
                sys.exit(1)
        else:
            print(json.dumps({
                "status": "failed",
                "progress": 0,
                "message": "failed",
                "phase": "extraction"
            }), flush=True)
            
            sys.exit(1)
        
    except Exception as e:
        print(json.dumps({
            "status": "failed",
            "progress": 0,
            "message": "failed",
            "phase": "extraction",
            "error": str(e)
        }), flush=True)
        
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
