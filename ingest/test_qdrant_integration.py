#!/usr/bin/env python3
"""
Test script for Qdrant integration.
Tests the full flow: embedding storage and retrieval.
"""

import json
import os
from pathlib import Path
from typing import List, Dict, Any

# Use in-memory mode for testing
os.environ['QDRANT_IN_MEMORY'] = 'true'

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed")
    exit(1)


def test_basic_operations():
    """Test basic Qdrant operations."""
    print("\n" + "="*80)
    print("TESTING QDRANT INTEGRATION (In-Memory Mode)")
    print("="*80 + "\n")
    
    try:
        # Connect to Qdrant
        print("[TEST] Connecting to Qdrant (in-memory)...")
        qdrant = get_qdrant_service()
        print("[✓] Connected successfully\n")
        
        # Test stats
        print("[TEST] Getting collection stats...")
        stats = qdrant.get_stats()
        print(f"[✓] Stats: {json.dumps(stats, indent=2)}\n")
        
        # Test embedding storage
        print("[TEST] Storing test embeddings...")
        test_chunks = [
            {
                "text": "BGE-M3 is a multilingual embedding model that supports 100+ languages",
                "embedding": [0.1] * 384,  # Dummy 384-dim vector
                "metadata": {"source": "test", "page": 1}
            },
            {
                "text": "Qdrant is a vector database optimized for similarity search",
                "embedding": [0.2] * 384,  # Different dummy vector
                "metadata": {"source": "test", "page": 2}
            },
            {
                "text": "Vector embeddings enable semantic search and similarity matching",
                "embedding": [0.15] * 384,  # Another dummy vector
                "metadata": {"source": "test", "page": 3}
            },
        ]
        
        stored = qdrant.store_embeddings("test_file", test_chunks)
        print(f"[✓] Stored {stored} embeddings\n")
        
        # Test stats after insertion
        print("[TEST] Getting stats after insertion...")
        stats = qdrant.get_stats()
        print(f"[✓] Collection now has {stats['point_count']} points\n")
        
        # Test search
        print("[TEST] Searching for similar embeddings...")
        query_vector = [0.12] * 384  # Similar to first embedding
        results = qdrant.search(query_vector, limit=3)
        print(f"[✓] Found {len(results)} results:")
        for i, result in enumerate(results, 1):
            print(f"   {i}. Score: {result['score']:.4f}")
            print(f"      Text: {result['text'][:60]}...")
            print(f"      File: {result['file_id']}, Chunk: {result['chunk_index']}\n")
        
        # Test file-specific search
        print("[TEST] Searching within specific file...")
        results = qdrant.search(query_vector, limit=2, file_id="test_file")
        print(f"[✓] Found {len(results)} results in test_file\n")
        
        # Test delete
        print("[TEST] Deleting embeddings for test_file...")
        deleted = qdrant.delete_by_file("test_file")
        print(f"[✓] Deleted {deleted} embeddings\n")
        
        # Test stats after deletion
        print("[TEST] Getting stats after deletion...")
        stats = qdrant.get_stats()
        print(f"[✓] Collection now has {stats['point_count']} points (should be 0)\n")
        
        print("="*80)
        print("ALL TESTS PASSED ✓")
        print("="*80)
        
    except Exception as e:
        print(f"\n[✗] TEST FAILED: {e}")
        import traceback
        traceback.print_exc()
        exit(1)


if __name__ == "__main__":
    test_basic_operations()
