#!/usr/bin/env python3
"""
Load existing embeddings from pipeline outputs into Qdrant.
Run once at startup to populate Qdrant with already-embedded documents.
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Any

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed")
    exit(1)


def load_existing_embeddings():
    """
    Scan pipeline/7_embeddings/outputs/ for existing embedded chunks
    and load them into Qdrant.
    """
    
    print("\n" + "="*80)
    print("LOADING EXISTING EMBEDDINGS INTO QDRANT")
    print("="*80 + "\n")
    
    # Find embedded chunk files
    embeddings_dir = Path(__file__).parent.parent / "pipeline" / "7_embeddings" / "outputs"
    
    if not embeddings_dir.exists():
        print(f"[INFO] No embeddings directory found at: {embeddings_dir}")
        return 0
    
    embedded_files = list(embeddings_dir.glob("*_embedded.jsonl"))
    
    if not embedded_files:
        print(f"[INFO] No embedded chunks found in: {embeddings_dir}")
        return 0
    
    print(f"[INFO] Found {len(embedded_files)} embedded chunk files\n")
    
    try:
        qdrant = get_qdrant_service()
        total_stored = 0
        
        for embedded_file in sorted(embedded_files):
            file_id = embedded_file.stem.replace("_embedded", "")
            print(f"[LOADING] {file_id}...")
            
            try:
                # Load chunks from JSONL
                chunks = []
                with open(embedded_file, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip():
                            chunks.append(json.loads(line))
                
                # Store in Qdrant
                # Validate embedding dimensions
                valid_chunks = []
                for chunk in chunks:
                    if 'embedding' in chunk:
                        embedding = chunk['embedding']
                        if isinstance(embedding, list) and len(embedding) == 1024:
                            valid_chunks.append(chunk)
                        else:
                            print(f"  Skipping chunk with invalid embedding size: {len(embedding) if isinstance(embedding, list) else 'N/A'}")
                    else:
                        print(f"  Skipping chunk without embedding field")
                
                if valid_chunks:
                    stored = qdrant.store_embeddings(file_id, valid_chunks)
                    total_stored += stored
                    print(f"  OK Loaded {stored} embeddings (skipped {len(chunks) - len(valid_chunks)} invalid)\n")
                else:
                    print(f"  Warning: No valid embeddings found\n")
                
            except Exception as e:
                print(f"  ✗ Error loading {file_id}: {e}\n")
                continue
        
        # Print stats
        print("="*80)
        stats = qdrant.get_stats()
        print(f"QDRANT COLLECTION STATS:")
        print(f"  Collection: {stats['collection_name']}")
        print(f"  Total embeddings: {stats['point_count']}")
        print(f"  Vector dimension: {stats['vector_size']}")
        print(f"  Distance metric: {stats['distance']}")
        print("="*80 + "\n")
        
        return total_stored
        
    except Exception as e:
        print(f"\n[ERROR] Failed to load embeddings: {e}")
        import traceback
        traceback.print_exc()
        return 0


if __name__ == "__main__":
    total = load_existing_embeddings()
    if total > 0:
        print(f"✓ Successfully loaded {total} embeddings into Qdrant\n")
    else:
        print(f"⚠ No embeddings loaded (this is OK on first run)\n")
