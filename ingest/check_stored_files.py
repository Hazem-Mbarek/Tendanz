#!/usr/bin/env python3
"""
Check what file_ids are stored in Qdrant
"""

import os
from qdrant_service import get_qdrant_service

os.chdir(os.path.dirname(__file__))

qdrant = get_qdrant_service()

# Get collection stats
stats = qdrant.get_stats()
print(f"Collection: {stats['collection_name']}")
print(f"Total points: {stats['point_count']}")

# Try to get a few points to see what file_ids are stored
try:
    # Create a dummy query to get some results
    dummy_vector = [0.0] * 1024
    results = qdrant.search(dummy_vector, limit=100, score_threshold=0.0)
    
    print(f"\nFound {len(results)} points with dummy search (threshold=0.0)")
    
    # Show first 10 results
    print(f"\nFirst 10 results:")
    for i, result in enumerate(results[:10], 1):
        print(f"  {i}. File: {result['file_id']}, Score: {result['score']:.4f}, Text: {result['text'][:60]}...")
    
    # Group by file_id
    file_ids = {}
    scores_by_file = {}
    for result in results:
        fid = result.get('file_id', 'UNKNOWN')
        if fid not in file_ids:
            file_ids[fid] = 0
            scores_by_file[fid] = []
        file_ids[fid] += 1
        scores_by_file[fid].append(result['score'])
    
    print(f"\nFile IDs in Qdrant:")
    for fid, count in sorted(file_ids.items()):
        avg_score = sum(scores_by_file[fid]) / len(scores_by_file[fid])
        min_score = min(scores_by_file[fid])
        max_score = max(scores_by_file[fid])
        print(f"  {fid}: {count} chunks, avg_score: {avg_score:.4f}, min: {min_score:.4f}, max: {max_score:.4f}")
        
except Exception as e:
    print(f"Error: {e}")
    import traceback
    traceback.print_exc()
