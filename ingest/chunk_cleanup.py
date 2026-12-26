"""
Post-processing cleanup for chunks:
1. Remove title-only chunks (merge into next chunk or drop)
2. Fix hierarchy from numbering patterns
3. Skip page headers/footers in titles
"""

import re
from typing import List, Dict, Optional, Tuple

def is_title_only(chunk: Dict) -> bool:
    """
    Check if chunk is title-only (breadcrumb = text content).
    Example: breadcrumb="TITRE I", text="TITRE I\n\nTITRE I" (just the title repeated)
    """
    text = chunk.get("text", "").strip()
    breadcrumb = chunk.get("breadcrumb", "").strip()
    
    if not text or not breadcrumb:
        return False
    
    # Extract body (after breadcrumb + blank lines)
    if "\n\n" in text:
        _, body = text.split("\n\n", 1)
    else:
        body = text
    
    body = body.strip()
    
    # Title-only if body is empty or just whitespace
    if not body or len(body) < 10:
        return True
    
    # Also title-only if body is just the breadcrumb or last breadcrumb component
    breadcrumb_parts = [p.strip() for p in breadcrumb.split(">")]
    for part in breadcrumb_parts:
        if body.lower() == part.lower():
            return True
    
    return False

def extract_last_heading(breadcrumb: str) -> str:
    """Extract the last component of a breadcrumb."""
    if ">" in breadcrumb:
        return breadcrumb.split(">")[-1].strip()
    return breadcrumb.strip()

def infer_level_from_numbering(text: str) -> Optional[int]:
    """
    Infer level from numbering pattern only (no hardcoded words).
    Returns 1,2,3 for heading levels, None for content.
    """
    text = text.strip()
    if not text:
        return None
    
    # Strip leading > (bullets)
    if text.startswith('>'):
        text = text[1:].strip()
    
    # Level 1: Keywords at start of text (TITRE, CLAUSE, etc.) OR roman numerals
    if re.match(r"^(TITRE|CHAPITRE|CLAUSE|FICHE|ANNEX|GLOSSAIRE)\s", text, re.IGNORECASE):
        return 1
    if re.match(r"^[IVX]{1,4}(\s+|$|[\.\-])", text):  # Roman numerals I, II, III, IV, etc.
        return 1
    
    # Level 2: "Article N" OR single number with dot "N."
    if re.match(r"^(Article|Art\.)\s+\d+", text, re.IGNORECASE):
        return 2
    # Single number + dot = level 2 (but not followed by another dot)
    if re.match(r"^\d+\s*[\.\-]\s+", text) and not re.match(r"^\d+\.\d+", text):
        return 2
    
    # Level 3: Multiple-part numbers "N.N", "N.N.N" OR letter bullets "a)", "(i)"
    if re.match(r"^\d+\.\d+", text):
        return 3
    if re.match(r"^[a-z]\)", text, re.IGNORECASE):
        return 3
    if re.match(r"^\([a-z]\)", text, re.IGNORECASE):
        return 3
    if re.match(r"^[ivxlc]+\)", text, re.IGNORECASE):
        return 3
    
    return None

def rebuild_breadcrumb_from_numbers(breadcrumb: str, current_text: str) -> str:
    """
    Rebuild breadcrumb based on numbering hierarchy.
    Example: "Clause A > 7. Garanties > 7.1 Dégats" should become "7.1 Dégats"
    if we're not in a Clause context.
    """
    parts = [p.strip() for p in breadcrumb.split(">")]
    current_level = infer_level_from_numbering(current_text)
    
    if current_level is None:
        return breadcrumb  # Not a heading, keep as-is
    
    # Filter breadcrumb to remove parent sections that shouldn't be in the hierarchy
    # Example: If current is level 2 (N.), drop any level 2+ ancestors
    result_parts = []
    for part in parts:
        part_level = infer_level_from_numbering(part)
        if part_level is None:
            # Not numbered, keep structural parts (Titre, Clause, etc.)
            if re.match(r"^(TITRE|CLAUSE|GLOSSAIRE)", part, re.IGNORECASE):
                result_parts.append(part)
        elif part_level < current_level:
            # Keep ancestors of lower level
            result_parts.append(part)
    
    # Add current heading
    result_parts.append(current_text)
    
    return " > ".join(result_parts)

def merge_title_only_chunks(chunks: List[Dict]) -> List[Dict]:
    """
    Remove title-only chunks and merge into next chunk.
    If a chunk is only a title, merge it into the next chunk's breadcrumb.
    If it's the last chunk, drop it.
    """
    result = []
    skip_next_breadcrumb = False
    inherited_breadcrumb = None
    
    for i, chunk in enumerate(chunks):
        if is_title_only(chunk):
            # Store the breadcrumb to inherit to next chunk
            inherited_breadcrumb = chunk.get("breadcrumb", "")
            skip_next_breadcrumb = True
            continue
        
        # If we inherited a breadcrumb from a title-only chunk, prepend it
        if inherited_breadcrumb and chunk.get("breadcrumb"):
            # Only prepend if it's not already in the breadcrumb
            if inherited_breadcrumb not in chunk.get("breadcrumb", ""):
                new_breadcrumb = f"{inherited_breadcrumb} > {chunk.get('breadcrumb')}"
                chunk = chunk.copy()
                chunk["breadcrumb"] = new_breadcrumb
        
        result.append(chunk)
        inherited_breadcrumb = None
    
    return result

def fix_hierarchy_from_numbering(chunks: List[Dict]) -> List[Dict]:
    """
    Fix breadcrumb hierarchy based on numbering patterns.
    Example: "Clause A > 7. Assistance > 8. Claims" should become "8. Claims"
    """
    result = []
    for chunk in chunks:
        text = chunk.get("text", "").strip()
        if not text:
            result.append(chunk)
            continue
        
        # Extract heading from start of text (before first \n\n or first line)
        if "\n\n" in text:
            heading = text.split("\n\n")[0].strip()
        else:
            heading = text.split("\n")[0].strip()
        
        # Rebuild breadcrumb based on numbering
        new_breadcrumb = rebuild_breadcrumb_from_numbers(chunk.get("breadcrumb", ""), heading)
        
        if new_breadcrumb != chunk.get("breadcrumb"):
            chunk = chunk.copy()
            chunk["breadcrumb"] = new_breadcrumb
        
        result.append(chunk)
    
    return result

def cleanup_chunks(chunks: List[Dict]) -> List[Dict]:
    """
    Apply all cleanup transformations.
    """
    # Step 1: Remove title-only chunks
    chunks = merge_title_only_chunks(chunks)
    
    # Step 2: Fix hierarchy from numbering
    chunks = fix_hierarchy_from_numbering(chunks)
    
    return chunks

if __name__ == "__main__":
    # Test
    test_chunks = [
        {"breadcrumb": "TITRE I", "text": "TITRE I\n\nTITRE I", "type": "text"},
        {"breadcrumb": "TITRE I > 1. Garanties", "text": "1. Garanties\n\nContent here", "type": "text"},
        {"breadcrumb": "TITRE I > 1. Garanties > 1.1 Details", "text": "1.1 Details\n\nMore content", "type": "text"},
    ]
    
    cleaned = cleanup_chunks(test_chunks)
    for c in cleaned:
        print(f"{c['breadcrumb']} | {c['text'][:40]}")
