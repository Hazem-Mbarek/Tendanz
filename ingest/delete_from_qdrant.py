#!/usr/bin/env python3
"""
Delete embeddings from Qdrant for a specific file.
Called by backend when a file is deleted.

Usage: python delete_from_qdrant.py <file_id>
"""

import sys
from pathlib import Path

try:
    from qdrant_service import get_qdrant_service
except ImportError:
    print("ERROR: qdrant-client not installed")
    sys.exit(1)


def main():
    """Delete embeddings from Qdrant for a file."""
    
    if len(sys.argv) < 2:
        print("Usage: python delete_from_qdrant.py <file_id>", file=sys.stderr)
        sys.exit(1)
    
    file_id = sys.argv[1]
    
    try:
        qdrant = get_qdrant_service()
        deleted_count = qdrant.delete_by_file(file_id)
        print(f"Deleted {deleted_count} embeddings for {file_id}")
        sys.exit(0)
    except Exception as e:
        print(f"Error deleting from Qdrant: {e}", file=sys.stderr)
        sys.exit(1)


if __name__ == "__main__":
    main()
