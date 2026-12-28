#!/usr/bin/env python3
"""
Manually test search with an actual encoded vector
"""

import os
import sys
import json
from pathlib import Path

# Add rag directory to path
sys.path.insert(0, str(Path(__file__).parent / "rag"))

from qdrant_service import get_qdrant_service
from query_encoder import QueryEncoder

os.chdir(os.path.dirname(__file__))

# Encode a simple query
print("[TEST] Encoding query...")
encoder = QueryEncoder()
query_vector = encoder.encode("Qu'est-ce qu'un conducteur habituel ?")
print(f"[TEST] Encoded vector length: {len(query_vector)}")
print(f"[TEST] Vector sample (first 5): {query_vector[:5]}")
print(f"[TEST] Vector range: min={min(query_vector):.4f}, max={max(query_vector):.4f}")

# Connect to Qdrant
print("[TEST] Connecting to Qdrant...")
qdrant = get_qdrant_service()

# Search with threshold 0.0 to get all results
print("[TEST] Searching with threshold 0.0...")
results = qdrant.search(query_vector, limit=5, file_id="CG3auto.pdf", score_threshold=0.0)

print(f"[TEST] Found {len(results)} results")
for i, result in enumerate(results, 1):
    print(f"\n{i}. Score: {result['score']:.4f}")
    print(f"   Text: {result['text'][:100]}...")
    print(f"   File: {result['file_id']}")

# Search with original threshold
print(f"\n[TEST] Searching with threshold 0.6...")
results = qdrant.search(query_vector, limit=5, file_id="CG3auto.pdf", score_threshold=0.6)
print(f"[TEST] Found {len(results)} results with threshold 0.6")
