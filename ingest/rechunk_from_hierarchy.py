"""
Re-chunk from saved hierarchy JSON
Takes already-extracted and hierarchical structured_doc JSON
Applies ONLY the HierarchicalChunker (no extraction/hierarchy logic)
Outputs chunks to specified directory
"""

import sys
import json
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent))

from chunk_hierarchical import create_hierarchical_chunks
from tokenizer import count_tokens, get_tokenizer_model_name


def rechunk_from_hierarchy(hierarchy_json_path: str, output_dir: str = None):
    """
    Re-chunk from saved hierarchy JSON file.
    
    Args:
        hierarchy_json_path: Path to hierarchy JSON (output from stage 3)
        output_dir: Output directory for chunks (default: data/chunks)
    
    Returns:
        (success, chunks, stats)
    """
    hierarchy_json_path = Path(hierarchy_json_path)
    
    if not hierarchy_json_path.exists():
        print(f"ERROR: Hierarchy file not found: {hierarchy_json_path}")
        return False, [], {}
    
    # Determine output directory
    if output_dir is None:
        output_dir = Path(__file__).parent.parent / "data" / "chunks"
    else:
        output_dir = Path(output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    print(f"\n{'='*80}")
    print(f"RE-CHUNK FROM HIERARCHY")
    print(f"{'='*80}\n")
    
    # === Load hierarchy ===
    
    print(f"[Load] Reading hierarchy JSON")
    try:
        with open(hierarchy_json_path, 'r', encoding='utf-8') as f:
            structured_doc = json.load(f)
        
        element_count = len(structured_doc.get('elements', []))
        doc_id = structured_doc.get('doc_id', 'unknown')
        source_file = structured_doc.get('source_file', 'unknown')
        product = structured_doc.get('product', 'unknown')
        
        print(f"  OK: Loaded hierarchy with {element_count} elements")
        print(f"  Doc ID: {doc_id[:16]}...")
        print(f"  Source: {source_file}")
        print(f"  Product: {product}")
    except Exception as e:
        print(f"  ERROR: Failed to load hierarchy: {str(e)}")
        return False, [], {}
    
    # === Create hierarchical chunks ===
    
    print(f"\n[Chunk] Creating hierarchical chunks")
    try:
        # Use HierarchicalChunker (Tendanz logic) directly on structured elements
        chunks = create_hierarchical_chunks(structured_doc.get('elements', []))
        print(f"  OK: Created {len(chunks)} chunks")
        
        # Build final chunk format with doc metadata
        final_chunks = []
        for chunk in chunks:
            # Extract title_path from breadcrumb
            breadcrumb = chunk.get('breadcrumb', '')
            title_path = [t.strip() for t in breadcrumb.split('>') if t.strip() and t.strip() != 'Document']
            
            final_chunk = {
                'chunk_id': chunk.get('chunk_id'),
                'doc_id': doc_id,
                'source_file': source_file,
                'product': product,
                'title_path': title_path,
                'text': chunk.get('text', ''),
                'page_start': chunk.get('page_start', 1),
                'page_end': chunk.get('page_end', 1),
                'elem_ids': chunk.get('elem_ids', []),
                'exclusion': chunk.get('exclusion', False),
                'token_count': chunk.get('token_count', 0),
                'tokenizer_model': chunk.get('tokenizer_model', 'BAAI/bge-m3'),
                'chunker_version': '0.1',
            }
            final_chunks.append(final_chunk)
        
        # Save JSONL
        stem = Path(source_file).stem
        output_file = output_dir / f"{stem}.jsonl"
        
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in final_chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        
        file_size_kb = output_file.stat().st_size / 1024
        print(f"  OK: Saved {len(final_chunks)} chunks to {output_file.name} ({file_size_kb:.1f}KB)")
    except Exception as e:
        print(f"  ERROR: Chunking failed: {str(e)}")
        import traceback
        traceback.print_exc()
        return False, [], {}
    
    # === Stats ===
    
    print(f"\n{'='*80}")
    print("STATISTICS")
    print(f"{'='*80}")
    
    token_counts = [c.get('token_count', 0) for c in final_chunks]
    median = sorted(token_counts)[len(token_counts)//2] if token_counts else 0
    avg = sum(token_counts) / len(token_counts) if token_counts else 0
    under_100 = len([t for t in token_counts if t < 100])
    over_800 = len([t for t in token_counts if t > 800])
    
    print(f"Total chunks: {len(final_chunks)}")
    print(f"Median tokens: {median:.0f}")
    print(f"Avg tokens: {avg:.0f}")
    print(f"Under 100 tokens: {under_100}")
    print(f"Over 800 tokens: {over_800}")
    print(f"{'='*80}\n")
    
    return True, final_chunks, {
        'chunk_count': len(final_chunks),
        'median_tokens': median,
        'avg_tokens': avg,
        'under_100': under_100,
        'over_800': over_800,
    }


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python rechunk_from_hierarchy.py <hierarchy_json_path> [output_dir]")
        print("Example: python rechunk_from_hierarchy.py pipeline/3_hierarchy/outputs/CG1SNR_filtered.json data/chunks")
        sys.exit(1)
    
    hierarchy_json_path = sys.argv[1]
    output_dir = sys.argv[2] if len(sys.argv) > 2 else None
    
    success, chunks, stats = rechunk_from_hierarchy(hierarchy_json_path, output_dir)
    sys.exit(0 if success else 1)
