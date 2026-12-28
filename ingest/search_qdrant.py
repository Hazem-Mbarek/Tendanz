#!/usr/bin/env python3
"""
Search Qdrant - Searches Qdrant collection for similar embeddings
Called by backend after encoding query.
Takes pre-encoded query vector and returns results.
"""

import os
import sys
import json
from typing import List, Dict, Any

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed or qdrant_service not found")
    sys.exit(1)


def search_file_collection(
    file_id: str,
    query_vector: List[float],
    top_k: int = 5,
    threshold: float = 0.6
) -> List[Dict[str, Any]]:
    """
    Search Qdrant collection for a specific file.
    
    Args:
        file_id: File identifier to search within
        query_vector: 1024-dim query embedding vector
        top_k: Number of results to return
        threshold: Minimum similarity score (0-1 for cosine)
    
    Returns:
        List of matching results
    """
    
    print(f"[SEARCH] File ID: {file_id}", file=sys.stderr)
    print(f"[SEARCH] Query vector dimension: {len(query_vector)}", file=sys.stderr)
    print(f"[SEARCH] Top K: {top_k}, Threshold: {threshold}", file=sys.stderr)
    
    # Validate query vector
    if not query_vector or len(query_vector) != 1024:
        print(
            f"ERROR: Invalid query vector dimension: {len(query_vector)} "
            f"(expected 1024)",
            file=sys.stderr
        )
        sys.exit(1)
    
    # Connect to Qdrant
    print(f"[SEARCH] Connecting to Qdrant...", file=sys.stderr)
    
    try:
        qdrant = get_qdrant_service()
        print(f"[SEARCH] Connected to Qdrant", file=sys.stderr)
    except Exception as e:
        print(f"ERROR: Failed to connect to Qdrant: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Search with file_id filter
    print(f"[SEARCH] Searching collection with file_id filter...", file=sys.stderr)
    
    try:
        results = qdrant.search(
            query_vector=query_vector,
            limit=top_k,
            file_id=file_id,
            score_threshold=threshold
        )
        
        print(f"[SEARCH] Found {len(results)} results", file=sys.stderr)
        
    except Exception as e:
        print(f"ERROR: Search failed: {e}", file=sys.stderr)
        sys.exit(1)
    
    # Format results for backend
    formatted_results = [
        {
            "text": r.get("text", ""),
            "score": r.get("score", 0),
            "file_id": r.get("file_id", file_id),
            "chunk_index": r.get("chunk_index", -1),
            "metadata": r.get("metadata", {}),
        }
        for r in results
    ]
    
    print(f"[SEARCH] Formatted {len(formatted_results)} results for backend", file=sys.stderr)
    
    # Output JSON wrapped in markers for backend parsing
    print("[RESULTS_START]")
    print(json.dumps(formatted_results, indent=2))
    print("[RESULTS_END]")
    
    return formatted_results


if __name__ == "__main__":
    if len(sys.argv) < 3:
        print("Usage: python search_qdrant.py <file_id> <query_vector_json> [top_k] [threshold]")
        print("Example: python search_qdrant.py CG2SR_embedded '[0.1, 0.2, ...]' 5 0.6")
        sys.exit(1)
    
    file_id = sys.argv[1]
    
    # Parse query vector from JSON
    try:
        query_vector = json.loads(sys.argv[2])
        if not isinstance(query_vector, list):
            raise ValueError("Query vector must be a JSON array")
    except json.JSONDecodeError as e:
        print(f"ERROR: Failed to parse query vector JSON: {e}", file=sys.stderr)
        sys.exit(1)
    
    top_k = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    threshold = float(sys.argv[4]) if len(sys.argv) > 4 else 0.3  # Default: 0.3 instead of 0.6
    
    search_file_collection(file_id, query_vector, top_k, threshold)
