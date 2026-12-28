"""CLI entry point: python -m chunker --input DIR --output DIR --config FILE"""

import argparse
import json
import logging
from pathlib import Path
from typing import Dict, List

from .config import load_config
from .tokens import init_tokenizer, count_tokens
from .load import filter_elements
from .hierarchy import build_hierarchy
from .units import build_units
from .pack import pack_units, merge_small_chunks
from .checks import run_acceptance_checks

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def process_document(doc: Dict, config) -> List[Dict]:
    """
    Process one stage 2 JSON document through all steps.
    
    Args:
        doc: Document from stage 2 JSON
        config: Config object
    
    Returns:
        List of chunk records
    """
    source_file = doc.get('source_file', 'unknown')
    logger.info(f"Processing: {source_file}")
    
    # Step 1: Filter
    logger.debug("  Step 1: Clean and filter")
    filtered, skip_log = filter_elements(doc, config)
    logger.info(f"    Filtered: {len(filtered)}/{len(doc['elements'])} elements kept")
    
    if skip_log:
        logger.debug(f"    Skipped: {len(skip_log)} elements")
    
    # Step 2: Hierarchy
    logger.debug("  Step 2: Build hierarchy")
    hierarchical, outline = build_hierarchy(filtered, config)
    logger.info(f"    Hierarchy built: {len(outline)} headings")
    
    # Print outline
    print(f"\n{'='*80}")
    print(f"OUTLINE: {source_file}")
    print(f"{'='*80}")
    for line in outline[:30]:
        print(line)
    if len(outline) > 30:
        print(f"... and {len(outline) - 30} more headings")
    print()
    
    # Step 3: Build units
    logger.debug("  Step 3: Build units")
    units = build_units(hierarchical)
    logger.info(f"    Units: {len(units)}")
    
    # Step 5: Pack
    logger.debug("  Step 5: Pack units")
    chunks = pack_units(units, config)
    logger.info(f"    Packed chunks: {len(chunks)}")
    
    # Step 6: Merge small
    logger.debug("  Step 6: Merge small chunks")
    merged = merge_small_chunks(chunks, config)
    logger.info(f"    After merge: {len(merged)}")
    
    # Finalize chunks: add all required fields
    final_chunks = []
    for chunk in merged:
        chunk_id = hash((doc['doc_id'], tuple(chunk.get('elem_ids', [])), chunk.get('text', ''))) & 0xffffffff
        chunk_id_hex = f"{chunk_id:016x}"
        
        page_start = min(chunk.get('pages', [1]))
        page_end = max(chunk.get('pages', [1]))
        
        final_chunk = {
            'chunk_id': chunk_id_hex,
            'doc_id': doc['doc_id'],
            'source_file': source_file,
            'product': doc.get('product', 'unknown'),
            'title_path': chunk.get('title_path', []),
            'text': chunk.get('text', ''),
            'page_start': page_start,
            'page_end': page_end,
            'elem_ids': chunk.get('elem_ids', []),
            'exclusion': chunk.get('exclusion', False),
            'token_count': count_tokens(chunk.get('text', ''), config['tokenizer']),
            'tokenizer_model': config['tokenizer'],
            'chunker_version': '0.1',
        }
        final_chunks.append(final_chunk)
    
    return final_chunks


def main():
    """Main CLI entry point."""
    parser = argparse.ArgumentParser(
        description='Chunker: Convert stage 2 JSON to chunks JSONL'
    )
    parser.add_argument('--input', required=True, help='Input directory (stage 2 JSON)')
    parser.add_argument('--output', required=True, help='Output directory (chunks JSONL)')
    parser.add_argument('--config', help='Config YAML file (uses default if not specified)')
    
    args = parser.parse_args()
    
    # Load config
    config = load_config(args.config)
    init_tokenizer(config['tokenizer'])
    
    input_dir = Path(args.input)
    output_dir = Path(args.output)
    output_dir.mkdir(parents=True, exist_ok=True)
    
    logger.info(f"Input: {input_dir}")
    logger.info(f"Output: {output_dir}")
    logger.info(f"Tokenizer: {config['tokenizer']}")
    logger.info(f"Max tokens: {config['max_tokens']}")
    
    # Process all stage 2 JSON files
    input_files = sorted(input_dir.glob('*_stage2_structure.json'))
    
    if not input_files:
        logger.error(f"No *_stage2_structure.json files found in {input_dir}")
        return 1
    
    logger.info(f"Found {len(input_files)} input files\n")
    
    all_chunks = []
    all_skipped = {}
    
    for input_file in input_files:
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                doc = json.load(f)
            
            chunks = process_document(doc, config)
            all_chunks.extend(chunks)
            
            # Write individual output file
            stem = input_file.stem.replace('_stage2_structure', '')
            output_file = output_dir / f"{stem}.jsonl"
            
            with open(output_file, 'w', encoding='utf-8') as f:
                for chunk in chunks:
                    f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
            
            logger.info(f"Wrote {len(chunks)} chunks to {output_file.name}\n")
        
        except Exception as e:
            logger.error(f"Error processing {input_file}: {e}")
            import traceback
            traceback.print_exc()
            return 1
    
    # Run acceptance checks
    logger.info(f"\n{'='*80}")
    logger.info("ACCEPTANCE CHECKS")
    logger.info(f"{'='*80}\n")
    
    passed, failed = run_acceptance_checks(all_chunks, input_dir)
    
    if failed:
        logger.error(f"\n{len(failed)} checks FAILED:")
        for check_name, reason in failed:
            logger.error(f"  ✗ {check_name}: {reason}")
        return 1
    else:
        logger.info(f"\n✓ All {len(passed)} checks PASSED")
        return 0


if __name__ == '__main__':
    exit(main())
