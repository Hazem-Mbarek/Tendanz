"""Steps 5 and 6: Pack units into chunks and merge small chunks."""

from typing import List, Dict, Tuple
import logging

from chunker_units import Unit
from chunker_tokens import count_tokens

logger = logging.getLogger(__name__)


def build_title_text(title_path: List[str], config: 'Config') -> Tuple[str, str]:
    """
    Build printed and full title.
    
    - printed: Drop outermost entries while exceeding title_max_tokens and has >1 entry
    - full: Keep all entries
    
    Args:
        title_path: List of heading texts
        config: Config object
    
    Returns:
        (printed_title, full_title)
    """
    title_max = config.get('title_max_tokens', 120)
    
    full_title = ' > '.join(title_path)
    printed_title = full_title
    
    # Trim printed title by dropping outermost entries
    while len(title_path) > 1 and count_tokens(printed_title) > title_max:
        # Drop first entry
        title_path = title_path[1:]
        printed_title = ' > '.join(title_path)
    
    return printed_title, full_title


def split_oversized_unit(unit: Unit, config: 'Config') -> List[Dict]:
    """
    Split a unit that exceeds max_tokens.
    
    Rules:
    - Split between lines (list items or table rows)
    - In lead unit, repeat lead line at top of each part
    - Single line above budget/2 is split at sentence ends, then words
    
    Args:
        unit: Unit to split
        config: Config object
    
    Returns:
        List of chunk dicts
    """
    max_tokens = config.get('max_tokens', 480)
    
    printed_title, full_title = build_title_text(unit.title_path, config)
    title_tokens = count_tokens(printed_title)
    budget = max_tokens - title_tokens - 2
    
    chunks = []
    current_lines = []
    current_tokens = 0
    lead_line = None
    
    # For lead units, extract lead line
    if unit.is_lead and unit.lines:
        lead_line = unit.lines[0]
        lines_to_process = unit.lines[1:]
    else:
        lines_to_process = unit.lines
    
    for line in lines_to_process:
        line_tokens = count_tokens(line)
        
        if current_tokens + line_tokens > budget:
            if current_lines:
                # Save current chunk
                chunk_text = '\n'.join(current_lines)
                if lead_line:
                    chunk_text = lead_line + '\n' + chunk_text
                
                chunks.append({
                    'title_path': unit.title_path,
                    'text': chunk_text,
                    'exclusion': unit.exclusion,
                })
            
            # If line is too big, split it
            if line_tokens > budget:
                sub_chunks = split_line(line, budget, lead_line, printed_title)
                chunks.extend(sub_chunks)
                current_lines = []
                current_tokens = 0
            else:
                # Start new chunk with this line
                current_lines = [line] if not lead_line else [lead_line, line]
                current_tokens = line_tokens
        else:
            current_lines.append(line)
            current_tokens += line_tokens
    
    # Final chunk
    if current_lines:
        chunk_text = '\n'.join(current_lines)
        chunks.append({
            'title_path': unit.title_path,
            'text': chunk_text,
            'exclusion': unit.exclusion,
        })
    
    return chunks


def split_line(line: str, budget: int, lead_line: str = None, printed_title: str = None) -> List[Dict]:
    """
    Split a single line by sentence, then words if needed.
    
    Args:
        line: Text line to split
        budget: Token budget
        lead_line: Optional lead line to prepend
        printed_title: Optional title to prepend to output
    
    Returns:
        List of chunk dicts with title prepended if provided
    """
    # Split at sentence ends
    import re
    sentences = re.split(r'([.!?])\s+', line)
    
    # Reconstruct sentences
    reconstructed = []
    for i in range(0, len(sentences) - 1, 2):
        sent = sentences[i].strip()
        if i + 1 < len(sentences):
            sent += sentences[i + 1]
        if sent:
            reconstructed.append(sent)
    
    if len(sentences) % 2 == 1 and sentences[-1].strip():
        reconstructed.append(sentences[-1].strip())
    
    if not reconstructed:
        reconstructed = [line]
    
    chunks = []
    current_text = ""
    
    for sent in reconstructed:
        if count_tokens(current_text + ' ' + sent) > budget:
            if current_text:
                text = current_text
                if lead_line:
                    text = lead_line + '\n' + text
                if printed_title:
                    text = printed_title + '\n\n' + text
                chunks.append({'text': text, 'exclusion': False})
            current_text = sent
        else:
            current_text += (' ' if current_text else '') + sent
    
    if current_text:
        text = current_text
        if lead_line:
            text = lead_line + '\n' + text
        if printed_title:
            text = printed_title + '\n\n' + text
        chunks.append({'text': text, 'exclusion': False})
    
    return chunks


def pack_units(units: List[Unit], config: 'Config') -> List[Dict]:
    """
    Step 5: Pack units into chunks.
    
    Rules:
    - Append unit to chunk if same path, same exclusion, body fits in budget
    - Otherwise start new chunk
    - IMPORTANT: Every chunk's text must start with its title
    
    Args:
        units: List of Unit objects
        config: Config object
    
    Returns:
        List of chunk dicts with title_path, text (with title prepended), exclusion, elem_ids
    """
    max_tokens = config.get('max_tokens', 480)
    
    chunks = []
    current_chunk = None
    current_lines = []
    current_elem_ids = []
    current_pages = []
    current_tokens = 0
    current_path = None
    
    for unit in units:
        printed_title, full_title = build_title_text(unit.title_path, config)
        title_tokens = count_tokens(printed_title)
        budget = max_tokens - title_tokens - 2  # -2 for newlines
        
        # Check if unit fits with current chunk
        unit_text = '\n'.join(unit.lines)
        unit_tokens = count_tokens(unit_text)
        
        if (current_chunk is not None and
            current_path == unit.title_path and
            current_chunk['exclusion'] == unit.exclusion and
            current_tokens + unit_tokens <= budget):
            
            # Append to current chunk
            current_lines.extend(unit.lines)
            current_elem_ids.extend(unit.elem_ids)
            current_pages.extend(unit.pages)
            current_tokens += unit_tokens
        
        else:
            # Save current chunk (with title prepended)
            if current_chunk:
                body_text = '\n'.join(current_lines)
                # FIX A2: Prepend title to text
                chunk_title, _ = build_title_text(current_path, config)
                current_chunk['text'] = chunk_title + '\n\n' + body_text
                current_chunk['elem_ids'] = current_elem_ids
                current_chunk['pages'] = current_pages
                chunks.append(current_chunk)
            
            # Check if unit needs splitting
            if unit_tokens > budget:
                sub_chunks = split_oversized_unit(unit, config)
                for sub in sub_chunks:
                    sub['title_path'] = unit.title_path
                    sub['exclusion'] = unit.exclusion
                    sub['elem_ids'] = unit.elem_ids
                    sub['pages'] = unit.pages
                chunks.extend(sub_chunks)
                current_chunk = None
            else:
                # Start new chunk
                current_chunk = {
                    'title_path': unit.title_path,
                    'exclusion': unit.exclusion,
                }
                current_lines = unit.lines[:]
                current_elem_ids = unit.elem_ids[:]
                current_pages = unit.pages[:]
                current_tokens = unit_tokens
                current_path = unit.title_path
    
    # Final chunk (with title prepended)
    if current_chunk:
        body_text = '\n'.join(current_lines)
        # FIX A2: Prepend title to text
        chunk_title, _ = build_title_text(current_path, config)
        current_chunk['text'] = chunk_title + '\n\n' + body_text
        current_chunk['elem_ids'] = current_elem_ids
        current_chunk['pages'] = current_pages
        chunks.append(current_chunk)
    
    return chunks


def merge_small_chunks(chunks: List[Dict], config: 'Config') -> List[Dict]:
    """
    Step 6: Merge very small chunks.
    
    One pass in order. Merge if:
    1. One is under min_tokens
    2. Same exclusion flag
    3. Common path prefix >= min(len(a), len(b)) - 1
    4. Merged text <= max_tokens
    
    Args:
        chunks: List of chunk dicts from step 5
        config: Config object
    
    Returns:
        Merged chunks
    """
    min_tokens = config.get('min_tokens', 100)
    max_tokens = config.get('max_tokens', 480)
    
    result = []
    
    for chunk in chunks:
        if not result:
            result.append(chunk)
            continue
        
        prev_chunk = result[-1]
        
        # Check merge conditions
        chunk_tokens = count_tokens(chunk.get('text', ''))
        prev_tokens = count_tokens(prev_chunk.get('text', ''))
        
        # Condition 1: One must be under min_tokens
        if not (chunk_tokens < min_tokens or prev_tokens < min_tokens):
            result.append(chunk)
            continue
        
        # Condition 2: Same exclusion flag
        if chunk.get('exclusion') != prev_chunk.get('exclusion'):
            result.append(chunk)
            continue
        
        # Condition 3: Common prefix check
        path_a = prev_chunk.get('title_path', [])
        path_b = chunk.get('title_path', [])
        min_len = min(len(path_a), len(path_b))
        
        # Find common prefix length
        common_len = 0
        for i in range(min(len(path_a), len(path_b))):
            if path_a[i] == path_b[i]:
                common_len += 1
            else:
                break
        
        required_len = max(1, min_len - 1)
        if common_len < required_len:
            result.append(chunk)
            continue
        
        # Condition 4: Merged text fits
        merged_text = prev_chunk.get('text', '') + '\n' + chunk.get('text', '')
        merged_tokens = count_tokens(merged_text)
        
        if merged_tokens > max_tokens:
            result.append(chunk)
            continue
        
        # Merge!
        merged_chunk = {
            'title_path': path_a[:common_len],
            'text': merged_text,
            'exclusion': chunk.get('exclusion'),
            'elem_ids': prev_chunk.get('elem_ids', []) + chunk.get('elem_ids', []),
            'pages': prev_chunk.get('pages', []) + chunk.get('pages', []),
        }
        result[-1] = merged_chunk
    
    return result
