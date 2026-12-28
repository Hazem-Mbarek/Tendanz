#!/usr/bin/env python3
"""
Re-embed all chunks with BGE-M3 (384-dim).
Use this to fix old 1024-dim embeddings.
"""

import json
from pathlib import Path

try:
    from embed_chunks import embed_chunks, save_embedded_chunks
except ImportError:
    print("ERROR: Failed to import embedding modules")
    exit(1)


def reembed_all():
    """Re-embed all chunks from pipeline/6_chunks/outputs/"""
    
    print("\n" + "="*80)
    print("RE-EMBEDDING ALL CHUNKS WITH BGE-M3 (384-DIM)")
    print("="*80 + "\n")
    
    chunks_dir = Path(__file__).parent.parent / "pipeline" / "6_chunks" / "outputs"
    
    if not chunks_dir.exists():
        print(f"[ERROR] Chunks directory not found: {chunks_dir}")
        return 0
    
    chunk_files = list(chunks_dir.glob("*.jsonl"))
    
    if not chunk_files:
        print(f"[ERROR] No chunk files found in {chunks_dir}")
        return 0
    
    print(f"[INFO] Found {len(chunk_files)} chunk files\n")
    
    total_reembedded = 0
    
    for chunk_file in sorted(chunk_files):
        file_id = chunk_file.stem
        print(f"[RE-EMBEDDING] {file_id}...")
        
        try:
            # Load chunks
            chunks = []
            with open(chunk_file, 'r', encoding='utf-8') as f:
                for line in f:
                    if line.strip():
                        chunks.append(json.loads(line))
            
            # Remove old embeddings if they exist
            for chunk in chunks:
                if 'embedding' in chunk:
                    del chunk['embedding']
            
            print(f"  Loaded {len(chunks)} chunks")
            
            # Re-embed with BGE-M3
            embedded_chunks = embed_chunks(chunks)
            
            # Save
            output_dir = Path(__file__).parent.parent / "pipeline" / "7_embeddings" / "outputs"
            output_file = output_dir / f"{file_id}_embedded.jsonl"
            
            save_embedded_chunks(embedded_chunks, output_file)
            
            # Verify embedding dimension
            with open(output_file, 'r') as f:
                first_chunk = json.loads(f.readline())
                embedding_dim = len(first_chunk.get('embedding', []))
            
            print(f"  OK Re-embedded {len(embedded_chunks)} chunks (dim: {embedding_dim})\n")
            total_reembedded += len(embedded_chunks)
            
        except Exception as e:
            print(f"  ERROR: {e}\n")
            continue
    
    print("="*80)
    print(f"OK Re-embedded {total_reembedded} total chunks")
    print("="*80 + "\n")
    
    return total_reembedded


if __name__ == "__main__":
    reembed_all()
