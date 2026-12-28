"""
Chunk Grouping - minimal merge to preserve granularity (plan.md approach)
Only merge chunks with identical breadcrumb AND identical text content.
This prevents over-consolidation and preserves document structure.
"""

from typing import List, Dict
import hashlib


def group_chunks(chunks: List[Dict]) -> List[Dict]:
    """
    Group chunks with identical breadcrumb AND content (exact duplicates only).
    Preserves granularity while removing true duplicates.
    
    Per plan.md: Final outputs should maintain 100-400 chunks per document
    (not aggressive 20-50 from old approach).
    """
    if not chunks:
        return []
    
    seen = {}  # (breadcrumb, content_hash) -> chunk
    result = []
    
    for chunk in chunks:
        breadcrumb = chunk.get("breadcrumb", "")
        text = chunk.get("text", "")
        
        # Create content hash for exact duplicate detection
        content_hash = hashlib.md5(text.encode()).hexdigest()
        key = (breadcrumb, content_hash)
        
        if key not in seen:
            # First occurrence - keep it
            seen[key] = chunk
            result.append(chunk)
        # else: exact duplicate, skip it
    
    return result

