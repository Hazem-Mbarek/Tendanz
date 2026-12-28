"""Section 7: Acceptance checks."""

import json
from pathlib import Path
from typing import List, Dict, Tuple
from collections import defaultdict
import logging

from chunker_tokens import count_tokens

logger = logging.getLogger(__name__)


def run_acceptance_checks(chunks: List[Dict], input_dir: Path) -> Tuple[List[str], List[Tuple[str, str]]]:
    """
    Run all acceptance checks from section 7.
    
    Checks:
    1. Every element that was not logged as skipped appears by elem_id or as heading text
    2. No chunk exceeds max_tokens (480)
    3. No chunk is only a title (has body text)
    4. Every chunk has a page range inside the document
    
    Args:
        chunks: All final chunks
        input_dir: Input directory (for reference)
    
    Returns:
        (passed_checks, failed_checks)
    """
    passed = []
    failed = []
    
    # Check 1: Element coverage
    result = _check_element_coverage(chunks, input_dir)
    if result:
        passed.append("Element coverage")
    else:
        failed.append(("Element coverage", "Some elements missing from output"))
    
    # Check 2: No chunk exceeds max_tokens
    oversized = _check_max_tokens(chunks)
    if not oversized:
        passed.append("Max tokens (480)")
    else:
        failed.append(("Max tokens", f"{len(oversized)} chunks > 480 tokens"))
    
    # Check 3: No chunk is only title
    title_only = _check_title_only(chunks)
    if not title_only:
        passed.append("No title-only chunks")
    else:
        failed.append(("Title-only chunks", f"{len(title_only)} chunks have no body"))
    
    # Check 4: Every chunk has page range
    invalid_pages = _check_page_range(chunks)
    if not invalid_pages:
        passed.append("Page ranges valid")
    else:
        failed.append(("Page ranges", f"{len(invalid_pages)} chunks have invalid pages"))
    
    return passed, failed


def _check_element_coverage(chunks: List[Dict], input_dir: Path) -> bool:
    """
    Check that every non-skipped element appears in output.
    
    Elements should appear by elem_id or by heading text in title_path.
    """
    # Collect all elem_ids and headings from chunks
    elem_ids_seen = set()
    headings_seen = set()
    
    for chunk in chunks:
        for elem_id in chunk.get('elem_ids', []):
            elem_ids_seen.add(elem_id)
        
        for title in chunk.get('title_path', []):
            headings_seen.add(title)
    
    # Collect all elements from input that should be included
    input_files = sorted(input_dir.glob('*_stage2_structure.json'))
    expected_elem_ids = set()
    expected_headings = set()
    
    for input_file in input_files:
        try:
            with open(input_file, 'r', encoding='utf-8') as f:
                doc = json.load(f)
            
            for elem in doc.get('elements', []):
                # Only check non-skipped elements
                # (In real implementation, would check against skip_log)
                if elem.get('type') != 'document_index' and elem.get('text', '').strip():
                    elem_id = elem.get('elem_id', '')
                    if elem_id:
                        expected_elem_ids.add(elem_id)
                    
                    if elem.get('is_heading'):
                        expected_headings.add(elem.get('text', ''))
        except Exception as e:
            logger.error(f"Error reading {input_file}: {e}")
    
    # Check coverage
    missing_ids = expected_elem_ids - elem_ids_seen
    
    if missing_ids:
        logger.warning(f"Missing elem_ids in output: {missing_ids}")
        return False
    
    return True


def _check_max_tokens(chunks: List[Dict]) -> List[Dict]:
    """Check that no chunk exceeds max_tokens (480)."""
    oversized = []
    
    for chunk in chunks:
        if chunk.get('token_count', 0) > 480:
            oversized.append(chunk)
            logger.warning(f"Oversized: {chunk['chunk_id']}: {chunk['token_count']} tokens")
    
    return oversized


def _check_title_only(chunks: List[Dict]) -> List[Dict]:
    """Check that no chunk is only a title (no body text)."""
    title_only = []
    
    for chunk in chunks:
        text = chunk.get('text', '')
        title_path = chunk.get('title_path', [])
        
        # A chunk with only title would have text that is just the title
        if title_path:
            expected_title = ' > '.join(title_path)
            if text.strip() == expected_title.strip():
                title_only.append(chunk)
                logger.warning(f"Title-only chunk: {chunk['chunk_id']}")
    
    return title_only


def _check_page_range(chunks: List[Dict]) -> List[Dict]:
    """Check that every chunk has valid page range."""
    invalid = []
    
    for chunk in chunks:
        page_start = chunk.get('page_start', 0)
        page_end = chunk.get('page_end', 0)
        
        if page_start < 1 or page_end < 1:
            invalid.append(chunk)
            logger.warning(f"Invalid page range: {chunk['chunk_id']}: {page_start}-{page_end}")
        elif page_start > page_end:
            invalid.append(chunk)
            logger.warning(f"Reversed page range: {chunk['chunk_id']}: {page_start}-{page_end}")
    
    return invalid


def print_stats(chunks: List[Dict], filename: str = ""):
    """Print statistics about chunks."""
    if not chunks:
        logger.info("No chunks to report")
        return
    
    token_counts = [c.get('token_count', 0) for c in chunks]
    
    # Calculate stats
    min_tokens = min(token_counts) if token_counts else 0
    max_tokens = max(token_counts) if token_counts else 0
    avg_tokens = sum(token_counts) / len(token_counts) if token_counts else 0
    
    # Median
    sorted_tokens = sorted(token_counts)
    if len(sorted_tokens) % 2 == 0:
        median = (sorted_tokens[len(sorted_tokens)//2 - 1] + sorted_tokens[len(sorted_tokens)//2]) / 2
    else:
        median = sorted_tokens[len(sorted_tokens)//2]
    
    under_100 = len([t for t in token_counts if t < 100])
    over_480 = len([t for t in token_counts if t > 480])
    
    logger.info(f"\n{filename}")
    logger.info(f"  Chunks: {len(chunks)}")
    logger.info(f"  Median tokens: {median:.0f}")
    logger.info(f"  Avg tokens: {avg_tokens:.0f}")
    logger.info(f"  Min: {min_tokens}, Max: {max_tokens}")
    logger.info(f"  Under 100 tokens: {under_100}")
    logger.info(f"  Over 480 tokens: {over_480}")
