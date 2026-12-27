"""
Chunk Grouping - merge chunks with identical breadcrumbs
"""

from typing import List, Dict


def group_chunks(chunks: List[Dict]) -> List[Dict]:
    """
    Group chunks with the same breadcrumb and merge their content.
    Reduces fragment duplication.
    """
    if not chunks:
        return []
    
    grouped = {}
    
    for chunk in chunks:
        breadcrumb = chunk.get("breadcrumb", "")
        
        if breadcrumb not in grouped:
            grouped[breadcrumb] = {
                "type": chunk.get("type"),
                "text": chunk.get("text", ""),
                "breadcrumb": breadcrumb,
                "page": chunk.get("page"),
                "elements": chunk.get("elements", []),
            }
        else:
            # Merge with existing chunk for this breadcrumb
            grouped[breadcrumb]["text"] += "\n" + chunk.get("text", "")
            grouped[breadcrumb]["elements"].extend(chunk.get("elements", []))
    
    return list(grouped.values())
