#!/usr/bin/env python3
"""
Embed chunks using BAAI/bge-m3
Runs after chunking pipeline to add embeddings to chunks.
Saves embedded chunks to pipeline/7_embeddings/outputs/
"""

import os
import json
import sys
import gc
import torch
from pathlib import Path
from typing import List, Dict, Any

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("ERROR: sentence-transformers not installed. Run: pip install -r requirements.txt")
    sys.exit(1)


def load_chunks(chunk_file: Path) -> List[Dict[str, Any]]:
    """Load chunks from JSONL file."""
    chunks = []
    with open(chunk_file, 'r', encoding='utf-8') as f:
        for line in f:
            if line.strip():
                chunks.append(json.loads(line))
    return chunks


def embed_chunks(chunks: List[Dict[str, Any]], model_name: str = "BAAI/bge-m3") -> List[Dict[str, Any]]:
    """
    Add embeddings to chunks using sentence-transformers.
    Optimized for speed with batching and efficient processing.
    
    Args:
        chunks: List of chunk dictionaries
        model_name: HuggingFace model identifier
    
    Returns:
        List of chunks with added 'embedding' field
    """
    
    # Set cache folder and prevent downloads
    os.environ['HF_HOME'] = str(Path.home() / '.cache' / 'huggingface')
    os.environ['HF_HUB_OFFLINE'] = '0'  # Allow loading from cache
    
    # Clear GPU memory before loading model
    if torch.cuda.is_available():
        print(f"[EMBEDDING] Clearing GPU memory...", flush=True)
        torch.cuda.empty_cache()
        torch.cuda.reset_peak_memory_stats()
    
    # Force garbage collection to free CPU memory
    gc.collect()
    
    print(f"[EMBEDDING] Loading model: {model_name} from cache", flush=True)
    # Load model with optimizations, from cache
    model = SentenceTransformer(model_name, device='cuda')
    # Set to eval mode for inference
    model.eval()
    
    # Extract text to embed
    texts = [chunk['text'] for chunk in chunks]
    
    print(f"[EMBEDDING] Encoding {len(texts)} chunks...", flush=True)
    
    # Use batch processing with reasonable batch size
    batch_size = 32  # Process 32 chunks at a time
    embeddings = model.encode(
        texts, 
        batch_size=batch_size,
        show_progress_bar=True, 
        convert_to_numpy=False,
        normalize_embeddings=False  # Don't normalize (saves compute)
    )
    
    # Clear GPU memory after encoding
    if torch.cuda.is_available():
        print(f"[EMBEDDING] Clearing GPU memory after encoding...", flush=True)
        torch.cuda.empty_cache()
    
    gc.collect()
    
    # Add embeddings to chunks
    for chunk, embedding in zip(chunks, embeddings):
        chunk['embedding'] = embedding.tolist()  # Convert to list for JSON serialization
    
    print(f"[EMBEDDING] Added embeddings to {len(chunks)} chunks", flush=True)
    return chunks


def save_embedded_chunks(chunks: List[Dict[str, Any]], output_file: Path) -> None:
    """Save chunks with embeddings to JSONL file."""
    output_file.parent.mkdir(parents=True, exist_ok=True)
    
    with open(output_file, 'w', encoding='utf-8') as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
    
    file_size_kb = output_file.stat().st_size / 1024
    print(f"[EMBEDDING] Saved {len(chunks)} embedded chunks to {output_file.name} ({file_size_kb:.1f}KB)", flush=True)


def main():
    """
    Main entry point for embedding chunks.
    Usage: python embed_chunks.py <chunk_file_path>
    """
    
    if len(sys.argv) < 2:
        print("Usage: python embed_chunks.py <chunk_file_path>", file=sys.stderr)
        print("Example: python embed_chunks.py pipeline/6_chunks/outputs/CG1SNR.jsonl", file=sys.stderr)
        sys.exit(1)
    
    chunk_file = Path(sys.argv[1])
    
    if not chunk_file.exists():
        print(f"ERROR: Chunk file not found: {chunk_file}", file=sys.stderr)
        sys.exit(1)
    
    file_name = chunk_file.stem  # e.g., "CG1SNR"
    
    print(f"[EMBEDDING] Processing: {file_name}", flush=True)
    
    try:
        # Load chunks
        print(f"[EMBEDDING] Loading chunks from {chunk_file.name}...", flush=True)
        chunks = load_chunks(chunk_file)
        print(f"[EMBEDDING] Loaded {len(chunks)} chunks", flush=True)
        
        # Embed chunks
        embedded_chunks = embed_chunks(chunks)
        
        # Save embedded chunks to file
        output_dir = Path(__file__).parent.parent / "pipeline" / "7_embeddings" / "outputs"
        output_file = output_dir / f"{file_name}_embedded.jsonl"
        
        save_embedded_chunks(embedded_chunks, output_file)
        
        result = {
            "status": "complete",
            "message": "complete",
            "chunk_count": len(embedded_chunks),
            "embedding_model": "BAAI/bge-m3",
            "output_file": str(output_file)
        }
        print(json.dumps(result), flush=True)
        sys.exit(0)  # SUCCESS - explicit exit 0
        
    except Exception as e:
        error_result = {
            "status": "failed",
            "message": str(e),
            "error": str(e)
        }
        print(json.dumps(error_result), flush=True)
        
        import traceback
        print(traceback.format_exc(), file=sys.stderr, flush=True)
        sys.exit(1)
        sys.exit(0)  # SUCCESS - explicit exit 0
        
    except Exception as e:
        error_result = {
            "status": "failed",
            "message": str(e),
            "error": str(e)
        }
        print(json.dumps(error_result), flush=True)
        
        import traceback
        print(traceback.format_exc(), file=sys.stderr, flush=True)
        sys.exit(1)


if __name__ == "__main__":
    main()
