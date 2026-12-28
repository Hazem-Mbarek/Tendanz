#!/usr/bin/env python3
"""
Search for similar embeddings in Qdrant.
Called by backend for RAG retrieval.

Usage: python search_embeddings.py <query_text> [file_id] [limit]
"""

import sys
import json
from typing import List, Dict, Any

try:
    from sentence_transformers import SentenceTransformer
    from qdrant_service import get_qdrant_service
except ImportError:
    print(json.dumps({"error": "Required packages not installed"}))
    sys.exit(1)


def search_embeddings(query_text: str, file_id: str = None, limit: int = 5) -> List[Dict[str, Any]]:
    """
    Search for similar embeddings.
    
    Args:
        query_text: Query text to search for
        file_id: Optional file ID to filter results
        limit: Maximum number of results
    
    Returns:
        List of search results
    """
    
    # Encode query text
    model = SentenceTransformer("BAAI/bge-m3", device='cuda')
    query_vector = model.encode(query_text).tolist()
    
    # Search in Qdrant
    qdrant = get_qdrant_service()
    results = qdrant.search(
        query_vector=query_vector,
        limit=limit,
        file_id=file_id if file_id != "all" else None,
        score_threshold=0.0
    )
    
    return results


def main():
    """Main entry point."""
    
    if len(sys.argv) < 2:
        print(json.dumps({"error": "Usage: python search_embeddings.py <query_text> [file_id] [limit]"}))
        sys.exit(1)
    
    query_text = sys.argv[1]
    file_id = sys.argv[2] if len(sys.argv) > 2 else None
    limit = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    
    try:
        results = search_embeddings(query_text, file_id, limit)
        print(json.dumps(results))
        sys.exit(0)
    except Exception as e:
        print(json.dumps({"error": str(e)}))
        sys.exit(1)


if __name__ == "__main__":
    main()
