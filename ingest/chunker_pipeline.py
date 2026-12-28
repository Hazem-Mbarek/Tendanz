"""
Tendanz Chunking Pipeline Orchestrator
Implements exact Tendanz logic: filter → hierarchy → units → pack → merge → finalize
"""

import json
import logging
from pathlib import Path
from typing import List, Dict, Tuple

from chunker_config import load_config
from chunker_tokens import init_tokenizer, count_tokens
from chunker_load import filter_elements
from chunker_hierarchy import build_hierarchy
from chunker_units import build_units
from chunker_pack import pack_units, merge_small_chunks
from chunker_checks import run_acceptance_checks

logging.basicConfig(level=logging.INFO, format='%(message)s')
logger = logging.getLogger(__name__)


def process_document(doc: Dict, config) -> Tuple[List[Dict], List[str]]:
    """
    Process one stage 2 JSON document through all Tendanz chunking steps.
    
    Args:
        doc: Document from stage 2 JSON (after extraction + hierarchy)
        config: Config object
    
    Returns:
        (final_chunks, outline)
    """
    source_file = doc.get('source_file', 'unknown')
    logger.info(f"Processing: {source_file}")
    
    # Step 1: Filter
    logger.info("  Step 1: Clean and filter elements")
    filtered, skip_log = filter_elements(doc, config)
    logger.info(f"    Filtered: {len(filtered)}/{len(doc['elements'])} elements kept")
    
    if skip_log:
        logger.debug(f"    Skipped: {len(skip_log)} elements")
    
    # Step 2: Hierarchy
    logger.info("  Step 2: Build hierarchy")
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
    logger.info("  Step 3: Build units")
    units = build_units(hierarchical)
    logger.info(f"    Units: {len(units)}")
    
    # Step 5: Pack
    logger.info("  Step 5: Pack units into chunks")
    chunks = pack_units(units, config)
    logger.info(f"    Packed chunks: {len(chunks)}")
    
    # Step 6: Merge small
    logger.info("  Step 6: Merge small chunks")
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
    
    return final_chunks, outline


def run_chunker_pipeline(doc: Dict, config_path: str = None) -> List[Dict]:
    """
    Main entry point: Run complete Tendanz chunking pipeline on a document.
    
    Args:
        doc: Document from stage 2 JSON (from extraction + hierarchy)
        config_path: Optional path to config YAML file
    
    Returns:
        List of final chunks
    """
    # Load config
    config = load_config(config_path)
    init_tokenizer(config['tokenizer'])
    
    logger.info(f"Tokenizer: {config['tokenizer']}")
    logger.info(f"Max tokens: {config['max_tokens']}")
    logger.info(f"Min tokens: {config['min_tokens']}")
    
    # Process document
    chunks, outline = process_document(doc, config)
    
    # Print statistics
    logger.info(f"\n{'='*80}")
    logger.info("CHUNKING STATISTICS")
    logger.info(f"{'='*80}")
    
    if chunks:
        token_counts = [c.get('token_count', 0) for c in chunks]
        median = sorted(token_counts)[len(token_counts)//2] if token_counts else 0
        avg = sum(token_counts) / len(token_counts) if token_counts else 0
        under_100 = len([t for t in token_counts if t < 100])
        over_480 = len([t for t in token_counts if t > 480])
        
        logger.info(f"Total chunks: {len(chunks)}")
        logger.info(f"Median tokens: {median}")
        logger.info(f"Avg tokens: {avg:.0f}")
        logger.info(f"Under 100 tokens: {under_100}")
        logger.info(f"Over 480 tokens: {over_480}")
    
    logger.info(f"{'='*80}\n")
    
    return chunks
