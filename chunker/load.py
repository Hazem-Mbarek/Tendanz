"""Step 1: Clean and filter elements."""

import unicodedata
import json
from pathlib import Path
from typing import List, Dict, Tuple
from collections import defaultdict
import logging

logger = logging.getLogger(__name__)


def clean_text(text: str) -> str:
    """
    Clean text: NFC normalize, replace control chars with space, collapse whitespace.
    
    Args:
        text: Raw text
    
    Returns:
        Cleaned text
    """
    # Unicode NFC normalization
    text = unicodedata.normalize('NFC', text)
    
    # Replace control characters with space (except newline/tab)
    cleaned = []
    for char in text:
        if ord(char) < 32 and char not in '\n\t':
            cleaned.append(' ')
        else:
            cleaned.append(char)
    text = ''.join(cleaned)
    
    # Collapse whitespace
    text = ' '.join(text.split())
    
    return text


def is_running_header(text: str, occurrences_per_page: Dict[str, List[int]], config: 'Config') -> bool:
    """
    Check if text is a running header.
    
    A text is a header if:
    - At most header.max_chars characters
    - Appears on at least header.min_pages pages
    - At least header.edge_ratio of occurrences are at page edges
      (first or last header.edge_distance elements)
    
    Args:
        text: Cleaned text
        occurrences_per_page: Dict of {text -> [positions]}
        config: Config object
    
    Returns:
        True if should skip as header
    """
    header_cfg = config.get('header', {})
    max_chars = header_cfg.get('max_chars', 120)
    min_pages = header_cfg.get('min_pages', 3)
    edge_distance = header_cfg.get('edge_distance', 2)
    edge_ratio = header_cfg.get('edge_ratio', 0.8)
    
    if len(text) > max_chars:
        return False
    
    if text not in occurrences_per_page:
        return False
    
    page_positions = occurrences_per_page[text]
    
    # Must appear on at least min_pages pages
    unique_pages = len(set(page_num for page_num, pos in page_positions))
    if unique_pages < min_pages:
        return False
    
    # At least edge_ratio must be at edges
    edge_count = sum(1 for page_num, pos in page_positions if pos < edge_distance or pos >= 1000 - edge_distance)
    if edge_count / len(page_positions) >= edge_ratio:
        return True
    
    return False


def load_threats(threats_dir: str, stem: str) -> set:
    """
    Load threat elem_ids from data/threats/{stem}.jsonl.
    
    Args:
        threats_dir: Directory containing threat files
        stem: PDF stem (e.g., 'CG3auto')
    
    Returns:
        Set of elem_ids to skip
    """
    threat_file = Path(threats_dir) / f"{stem}.jsonl"
    threats = set()
    
    if not threat_file.exists():
        logger.warning(f"Threats file not found: {threat_file}")
        return threats
    
    try:
        with open(threat_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    obj = json.loads(line)
                    elem_id = obj.get('elem_id')
                    reason = obj.get('reason', 'unknown')
                    if elem_id:
                        threats.add(elem_id)
                        logger.debug(f"Threat: {elem_id} ({reason})")
    except Exception as e:
        logger.error(f"Error loading threats: {e}")
    
    return threats


def filter_elements(doc: Dict, config: 'Config') -> Tuple[List[Dict], Dict]:
    """
    Step 1: Clean and filter elements.
    
    Args:
        doc: Document from stage 2 JSON
        config: Config object
    
    Returns:
        (filtered_elements, skip_log)
    """
    skip_types = config.get('skip_types', [])
    threats_dir = config.get('threats_dir', 'data/threats')
    
    # Get PDF stem from source_file
    source_file = doc.get('source_file', 'unknown')
    stem = Path(source_file).stem
    
    # Load threats
    threats = load_threats(threats_dir, stem)
    
    # First pass: collect page positions and text occurrences
    text_positions = defaultdict(list)  # text -> [(page, position_on_page)]
    page_elements = defaultdict(list)  # page -> [element]
    
    for elem in doc.get('elements', []):
        page = elem.get('page', 1)
        page_elements[page].append(elem)
    
    # Build position map
    for page in sorted(page_elements.keys()):
        for pos, elem in enumerate(page_elements[page]):
            text = elem.get('text', '').strip()
            if text:
                text_positions[text].append((page, pos))
    
    # Second pass: filter
    filtered = []
    skip_log = {}
    
    for elem in doc.get('elements', []):
        elem_id = elem.get('elem_id', 'unknown')
        elem_type = elem.get('type', '')
        text = elem.get('text', '')
        page = elem.get('page', 1)
        
        # Clean text
        cleaned_text = clean_text(text)
        
        # Check skip conditions
        skip_reason = None
        
        if elem_type in skip_types:
            skip_reason = f"type {elem_type}"
        elif elem_id in threats:
            skip_reason = "threat"
        elif elem_type != 'table' and not cleaned_text:
            skip_reason = "empty after cleaning"
        elif is_running_header(cleaned_text, text_positions, config):
            skip_reason = "running header"
        
        if skip_reason:
            skip_log[elem_id] = skip_reason
            logger.debug(f"Skip {elem_id}: {skip_reason}")
            continue
        
        # Update element with cleaned text
        elem['text'] = cleaned_text
        filtered.append(elem)
    
    return filtered, skip_log
