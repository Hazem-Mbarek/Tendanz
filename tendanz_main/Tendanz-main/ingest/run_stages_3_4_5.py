"""
Run stages 3, 4, 5 using stage 2 structure outputs.
Processes each stage 2 output file through chunking, merging, and post-processing.
"""

import json
import logging
from pathlib import Path
from typing import List, Dict

from chunk_hierarchical import create_hierarchical_chunks
from group import group_chunks
from postprocess import postprocess_chunks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

STAGE2_DIR = Path("../pipeline_outputs/stage_2_structure")
STAGE3_DIR = Path("../pipeline_outputs/stage_3_chunks")
STAGE4_DIR = Path("../pipeline_outputs/stage_4_merged")
STAGE5_DIR = Path("../pipeline_outputs/stage_5_final")

# Create output directories
for d in [STAGE3_DIR, STAGE4_DIR, STAGE5_DIR]:
    d.mkdir(parents=True, exist_ok=True)


def run_stages_3_4_5(stage2_file: Path) -> None:
    """Process a stage 2 output through stages 3, 4, 5."""
    
    print(f"\n{'='*80}")
    print(f"Processing: {stage2_file.name}")
    print(f"{'='*80}\n")
    
    # Load stage 2 output
    with open(stage2_file, 'r', encoding='utf-8') as f:
        structured_doc = json.load(f)
    
    doc_id = structured_doc.get('doc_id', 'unknown')
    source_file = structured_doc.get('source_file', stage2_file.stem.replace('_stage2_structure', '.pdf'))
    product = structured_doc.get('product', 'unknown')
    
    print(f"  Doc ID: {doc_id[:16]}...")
    print(f"  Product: {product}")
    print(f"  Elements: {len(structured_doc.get('elements', []))}")
    
    # Stage 3: Hierarchical Chunking
    print(f"\n[STAGE 3] Hierarchical Chunking")
    chunks = create_hierarchical_chunks(structured_doc['elements'])
    print(f"  Created: {len(chunks)} chunks")
    
    # Save stage 3
    stage3_file = STAGE3_DIR / f"{stage2_file.stem.replace('_stage2_structure', '_stage3_chunks')}.json"
    with open(stage3_file, 'w', encoding='utf-8') as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)
    print(f"  Saved: {stage3_file.name}")
    
    # Stage 4: Group/Merge Similar
    print(f"\n[STAGE 4] Merge Similar Chunks")
    before_merge = len(chunks)
    chunks = group_chunks(chunks)
    merged_count = before_merge - len(chunks)
    print(f"  Before merge: {before_merge}")
    print(f"  After merge: {len(chunks)}")
    print(f"  Merged: {merged_count} chunks")
    
    # Save stage 4
    stage4_file = STAGE4_DIR / f"{stage2_file.stem.replace('_stage2_structure', '_stage4_merged')}.json"
    with open(stage4_file, 'w', encoding='utf-8') as f:
        json.dump(chunks, f, ensure_ascii=False, indent=2)
    print(f"  Saved: {stage4_file.name}")
    
    # Stage 5: Post-processing
    print(f"\n[STAGE 5] Post-Processing")
    before_postprocess = len(chunks)
    chunks = postprocess_chunks(chunks, doc_id, source_file, product)
    
    # Token stats
    total_tokens = sum(c.get("token_count", 0) for c in chunks)
    avg_tokens = total_tokens / len(chunks) if chunks else 0
    over_800 = len([c for c in chunks if c.get("token_count", 0) > 800])
    
    print(f"  Final chunks: {len(chunks)}")
    print(f"  Total tokens: {total_tokens}")
    print(f"  Avg per chunk: {avg_tokens:.0f}")
    print(f"  Chunks > 800 tokens: {over_800}")
    
    # Save stage 5
    stage5_file = STAGE5_DIR / f"{stage2_file.stem.replace('_stage2_structure', '_stage5_final')}.jsonl"
    with open(stage5_file, 'w', encoding='utf-8') as f:
        for chunk in chunks:
            f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
    print(f"  Saved: {stage5_file.name}")
    
    print(f"\n  ✓ Complete")


def main():
    """Process all stage 2 outputs."""
    stage2_files = sorted(STAGE2_DIR.glob("*_stage2_structure.json"))
    
    if not stage2_files:
        print(f"No stage 2 files found in {STAGE2_DIR}")
        return
    
    print(f"\nFound {len(stage2_files)} stage 2 outputs\n")
    
    for stage2_file in stage2_files:
        try:
            run_stages_3_4_5(stage2_file)
        except Exception as e:
            print(f"  ✗ ERROR: {e}")
            logger.exception(e)
    
    print(f"\n{'='*80}")
    print(f"Complete: {len(stage2_files)} PDFs processed")
    print(f"{'='*80}\n")
    
    # Summary
    stage5_files = sorted(STAGE5_DIR.glob("*_stage5_final.jsonl"))
    if stage5_files:
        print("Stage 5 Output Summary:")
        for stage5_file in stage5_files:
            with open(stage5_file, 'r', encoding='utf-8') as f:
                chunk_count = sum(1 for _ in f)
            print(f"  {stage5_file.name}: {chunk_count} chunks")


if __name__ == "__main__":
    main()
