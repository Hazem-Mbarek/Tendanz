#!/usr/bin/env python3
"""
Load Embeddings to Qdrant - Loads JSONL embeddings into Qdrant collection
Called by backend when user picks a file in chat.
Idempotent: Safe to call multiple times for same file.
"""

import os
import sys
import json
from pathlib import Path
from typing import List, Dict, Any

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed or qdrant_service not found")
    sys.exit(1)


def load_file_embeddings(file_id: str) -> int:
    """
    Load embeddings from JSONL file into Qdrant collection.
    
    Args:
        file_id: File identifier (e.g., 'CG2SR_embedded', 'CG3auto', 'CG3auto.pdf')
    
    Returns:
        Number of embeddings loaded
    """
    
    try:
        # Find JSONL file
        # file_id may have .pdf/.docx/etc suffix and/or _embedded suffix
        file_base = file_id
        
        # Remove file extensions (.pdf, .docx, .txt, etc.)
        if "." in file_base:
            file_base = file_base.rsplit(".", 1)[0]
        
        # Remove _embedded suffix if present
        if file_base.endswith("_embedded"):
            file_base = file_base[:-9]
        
        embeddings_file = (
            Path(__file__).parent.parent 
            / "pipeline" / "7_embeddings" / "outputs" 
            / f"{file_base}_embedded.jsonl"
        )
        
        print(f"[LOAD] File ID: {file_id}")
        print(f"[LOAD] Looking for: {embeddings_file}")
        
        if not embeddings_file.exists():
            print(f"ERROR: Embeddings file not found: {embeddings_file}")
            sys.exit(1)
        
        # Load chunks from JSONL
        print(f"[LOAD] Reading embeddings from JSONL...")
        chunks: List[Dict[str, Any]] = []
        
        with open(embeddings_file, 'r', encoding='utf-8') as f:
            for line_num, line in enumerate(f, 1):
                if not line.strip():
                    continue
                
                try:
                    chunk = json.loads(line)
                    chunks.append(chunk)
                except json.JSONDecodeError as e:
                    print(f"[LOAD] Warning: Failed to parse line {line_num}: {e}")
                    continue
        
        if not chunks:
            print(f"ERROR: No chunks loaded from {embeddings_file}")
            sys.exit(1)
        
        print(f"[LOAD] Loaded {len(chunks)} chunks from JSONL")
        
        # Connect to Qdrant
        print(f"[LOAD] Connecting to Qdrant (persistent storage mode)...")
        
        qdrant = get_qdrant_service()
        print(f"[LOAD] Connected to Qdrant")
        
        # Store embeddings (idempotent - replaces existing)
        print(f"[LOAD] Storing {len(chunks)} embeddings in Qdrant for file_id: {file_id}...")
        
        stored_count = qdrant.store_embeddings(file_id, chunks)
        print(f"[LOAD] Stored {stored_count} embeddings in Qdrant")
        
        # Get stats
        stats = qdrant.get_stats()
        print(f"[LOAD] Collection stats: {stats['point_count']} total points")
        
        # Output marker for backend parsing
        print(f"LOADED:{stored_count}")
        
        return stored_count
    
    except Exception as e:
        print(f"ERROR: Exception in load_file_embeddings: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python load_embeddings_to_qdrant.py <file_id>")
        print("Example: python load_embeddings_to_qdrant.py CG2SR_embedded")
        sys.exit(1)
    
    try:
        file_id = sys.argv[1]
        load_file_embeddings(file_id)
    except Exception as e:
        print(f"ERROR: Uncaught exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
