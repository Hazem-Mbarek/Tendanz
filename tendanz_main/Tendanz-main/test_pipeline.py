#!/usr/bin/env python3
"""
Quick test: run pipeline on one PDF and inspect output.
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent / "ingest"))

from pipeline import IngestPipeline


def main():
    """Test on first PDF."""
    pipeline = IngestPipeline()
    
    # Test on CG3auto (smallest file)
    pdf_path = "data/knowledge/CG3auto.pdf"
    product = "auto"
    
    try:
        print(f"Testing pipeline on {pdf_path}...\n")
        chunks, doc_id = pipeline.ingest(pdf_path, product)
        
        # Show summary
        print("\n" + "=" * 60)
        print("CHUNK SUMMARY")
        print("=" * 60)
        print(f"Doc ID: {doc_id}")
        print(f"Total chunks: {len(chunks)}")
        
        # Breakdown by type
        types = {}
        for chunk in chunks:
            chunk_type = chunk.get("type", "unknown")
            types[chunk_type] = types.get(chunk_type, 0) + 1
        
        print("\nChunk types:")
        for chunk_type, count in sorted(types.items()):
            print(f"  {chunk_type}: {count}")
        
        # Token stats
        tokens = [c.get("token_count", 0) for c in chunks]
        print(f"\nToken statistics:")
        print(f"  Min: {min(tokens) if tokens else 0}")
        print(f"  Max: {max(tokens) if tokens else 0}")
        print(f"  Avg: {sum(tokens) // len(tokens) if tokens else 0}")
        
        # Show sample chunks
        print("\n" + "=" * 60)
        print("SAMPLE CHUNKS (first 3)")
        print("=" * 60)
        for i, chunk in enumerate(chunks[:3]):
            print(f"\nChunk {i+1}:")
            print(f"  ID: {chunk['chunk_id']}")
            print(f"  Type: {chunk['type']}")
            print(f"  Breadcrumb: {chunk['breadcrumb']}")
            print(f"  Tokens: {chunk['token_count']}")
            print(f"  Text: {chunk['text'][:100]}...")
        
        print("\n" + "=" * 60)
        print("✓ Pipeline test passed!")
        print("=" * 60)
        
    except Exception as e:
        print(f"\n✗ Error: {e}")
        import traceback
        traceback.print_exc()
        sys.exit(1)


if __name__ == "__main__":
    main()
