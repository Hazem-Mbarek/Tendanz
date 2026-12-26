"""
Verify that all source elements appear in output chunks.
Fail if any paragraph or list item is missing.
"""

import json
from pathlib import Path
from typing import List, Dict, Set

def extract_all_text(elements: List[Dict]) -> Set[str]:
    """Extract all text snippets from source elements (excluding headings-only)."""
    texts = set()
    for elem in elements:
        text = elem.get("text", "").strip()
        if not text:
            continue
        # Skip elements that are purely structural (all-caps section markers)
        if text.isupper() and len(text) < 100:
            continue
        # Add text snippets (first 50 chars as ID)
        texts.add(text[:100])
    return texts

def extract_chunk_text(chunks: List[Dict]) -> Set[str]:
    """Extract all text snippets from chunks (after breadcrumb)."""
    texts = set()
    for chunk in chunks:
        text = chunk.get("text", "").strip()
        if not text:
            continue
        # Remove breadcrumb (everything before first blank line)
        if "\n\n" in text:
            body = text.split("\n\n", 1)[1]
        else:
            body = text
        # Add text snippets (first 50 chars as ID)
        if body:
            texts.add(body[:100])
    return texts

def verify_completeness(parsed_elements: List[Dict], chunks: List[Dict]) -> bool:
    """
    Verify all source content appears in chunks.
    Returns True if complete, False if content is missing.
    """
    source_texts = extract_all_text(parsed_elements)
    chunk_texts = extract_chunk_text(chunks)
    
    missing = source_texts - chunk_texts
    
    if missing:
        print(f"FAIL: {len(missing)} source paragraphs missing from chunks:")
        for m in list(missing)[:5]:
            print(f"  - {m}...")
        return False
    else:
        print(f"PASS: All {len(source_texts)} source paragraphs in chunks")
        return True

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 3:
        print("Usage: verify_completeness.py <parsed_jsonl> <chunks_jsonl>")
        sys.exit(1)
    
    parsed_file = Path(sys.argv[1])
    chunks_file = Path(sys.argv[2])
    
    parsed = [json.loads(l) for l in open(parsed_file, encoding="utf-8")]
    chunks = [json.loads(l) for l in open(chunks_file, encoding="utf-8")]
    
    result = verify_completeness(parsed, chunks)
    sys.exit(0 if result else 1)
