#!/usr/bin/env python3
"""
Query Encoder - Encodes user queries to 1024-dim BGE-M3 embeddings
Standalone script called by backend for each query.
"""

import os
import sys
import json
from pathlib import Path
from typing import List

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    print("ERROR: sentence-transformers not installed")
    sys.exit(1)

# Handle imports
try:
    from rag.rag_config import RAG_CONFIG
except ImportError:
    # Fallback to inline config
    RAG_CONFIG = {
        "embedding_model": "BAAI/bge-m3",
        "embedding_dim": 1024,
    }


def encode_query(query: str) -> List[float]:
    """
    Encode a query text to 1024-dim BGE-M3 vector.
    
    Args:
        query: User query text
    
    Returns:
        List of 1024 floats
    """
    if not query or not query.strip():
        print("ERROR: Query cannot be empty", file=sys.stderr)
        sys.exit(1)
    
    model_name = RAG_CONFIG.get("embedding_model", "BAAI/bge-m3")
    embedding_dim = RAG_CONFIG.get("embedding_dim", 1024)
    
    print(f"[ENCODE] Loading model: {model_name}", file=sys.stderr)
    
    # Set cache directory
    os.environ['HF_HOME'] = str(os.path.expanduser('~/.cache/huggingface'))
    
    try:
        # Load model with error handling
        try:
            print(f"[ENCODE] Initializing model with device=cpu", file=sys.stderr)
            model = SentenceTransformer(model_name, device='cpu', trust_remote_code=True)
            print(f"[ENCODE] Model loaded successfully", file=sys.stderr)
            model.eval()
        except Exception as model_err:
            print(f"ERROR: Failed to load model: {str(model_err)}", file=sys.stderr)
            import traceback
            traceback.print_exc(file=sys.stderr)
            sys.exit(1)
        
        print(f"[ENCODE] Encoding query: {query[:50]}...", file=sys.stderr)
        
        try:
            # Encode query
            embedding = model.encode(query, convert_to_numpy=True)
        except Exception as encode_err:
            print(f"ERROR: Failed to encode: {encode_err}", file=sys.stderr)
            sys.exit(1)
        
        # Validate dimension
        if len(embedding) != embedding_dim:
            print(
                f"ERROR: Unexpected embedding dimension: {len(embedding)} "
                f"(expected {embedding_dim})",
                file=sys.stderr
            )
            sys.exit(1)
        
        # Convert to list
        embedding_list = embedding.tolist()
        
        print(f"[ENCODE] Successfully encoded to {len(embedding_list)}-dim vector", file=sys.stderr)
        
        # Output JSON wrapped in markers (to stdout so backend can parse)
        print("[ENCODING_START]")
        print(json.dumps(embedding_list))
        print("[ENCODING_END]", flush=True)
        
        # Cleanup quietly
        try:
            del model
        except:
            pass
        
    except Exception as e:
        print(f"ERROR: Uncaught exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python encode_query.py '<query_text>'", file=sys.stderr)
        sys.exit(1)
    
    query = sys.argv[1]
    try:
        encode_query(query)
        sys.exit(0)
    except SystemExit as e:
        sys.exit(e.code if e.code else 0)
    except Exception as e:
        print(f"ERROR: Uncaught exception: {e}", file=sys.stderr)
        import traceback
        traceback.print_exc(file=sys.stderr)
        sys.exit(1)
