#!/usr/bin/env python3
"""
Check Qdrant status and show statistics.
"""

import os
import sys

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed")
    sys.exit(1)


def main():
    print("\n" + "="*80)
    print("QDRANT STATUS CHECK")
    print("="*80 + "\n")
    
    try:
        qdrant = get_qdrant_service()
        
        print("✓ Qdrant connected successfully\n")
        
        # Get stats
        stats = qdrant.get_stats()
        
        print(f"Collection: {stats['collection_name']}")
        print(f"Total embeddings: {stats['point_count']}")
        print(f"Vector dimension: {stats['vector_size']}")
        print(f"Distance metric: {stats['distance']}")
        
        print("\n" + "="*80)
        
        if stats['point_count'] > 0:
            print(f"✓ Qdrant is RUNNING and storing {stats['point_count']} embeddings")
        else:
            print("⚠ Qdrant is RUNNING but empty (no embeddings stored yet)")
        
        print("="*80 + "\n")
        
        return 0
        
    except Exception as e:
        print(f"✗ Qdrant is NOT RUNNING or not accessible")
        print(f"Error: {e}\n")
        print("="*80 + "\n")
        return 1


if __name__ == "__main__":
    sys.exit(main())
