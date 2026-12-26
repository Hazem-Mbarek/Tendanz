"""
Step 5: Group/merge chunks
Merge all consecutive chunks with the same breadcrumb, ignoring type.
Set type after merging based on heading or lead-in content.
"""

import re
from typing import List, Dict

from tokenizer import count_tokens, get_tokenizer_model_name


class ChunkGrouper:
    """Merge consecutive chunks with same breadcrumb."""
    
    def __init__(self):
        pass
    
    @staticmethod
    def determine_type(text: str, original_types: List[str]) -> str:
        """
        Determine chunk type after merging.
        - "exclusion" only if heading says so or text starts with "Sont exclus"
        - "definition" if glossary-related
        - "table" if any original was table
        - "text" otherwise
        """
        lower_text = text.lower()
        
        # If any original chunk was a table, keep it
        if "table" in original_types:
            return "table"
        
        # Glossary/definition
        if any(x in lower_text for x in ["glossaire", "définition", "lexique"]):
            return "definition"
        
        # Exclusion: ONLY if heading says so or starts with "Sont exclus"
        # Don't tag as exclusion just because word appears
        if "exclusion" in lower_text:
            # Check if it's in heading (before first newline)
            first_line = text.split('\n')[0]
            if "exclusion" in first_line.lower():
                return "exclusion"
        
        if lower_text.lstrip().startswith("sont exclus"):
            return "exclusion"
        
        # Default to text
        return "text"
    
    def merge_chunks(self, chunks: List[Dict]) -> List[Dict]:
        """
        Merge all consecutive chunks with same breadcrumb.
        
        Args:
            chunks: List of chunks from chunking step
        
        Returns:
            List of merged chunks
        """
        if not chunks:
            return []
        
        merged = []
        current_group = []
        current_breadcrumb = None
        
        for chunk in chunks:
            breadcrumb = chunk.get("breadcrumb")
            
            if breadcrumb != current_breadcrumb:
                # New breadcrumb: save previous group
                if current_group:
                    merged_chunk = self._merge_group(current_group)
                    merged.append(merged_chunk)
                
                # Start new group
                current_group = [chunk]
                current_breadcrumb = breadcrumb
            else:
                # Same breadcrumb: add to current group
                current_group.append(chunk)
        
        # Save final group
        if current_group:
            merged_chunk = self._merge_group(current_group)
            merged.append(merged_chunk)
        
        return merged
    
    def _merge_group(self, chunks: List[Dict]) -> Dict:
        """Merge a group of chunks with same breadcrumb."""
        if len(chunks) == 1:
            return chunks[0].copy()
        
        # Collect metadata
        breadcrumb = chunks[0].get("breadcrumb")
        page_start = min(c.get("page_start", 999) for c in chunks)
        page_end = max(c.get("page_end", 0) for c in chunks)
        original_types = [c.get("type", "text") for c in chunks]
        
        # Merge text: extract body (remove breadcrumb prefix), merge bodies, prepend breadcrumb once
        body_texts = []
        for chunk in chunks:
            text = chunk.get("text", "").strip()
            if text:
                # Remove breadcrumb prefix if present (format: "breadcrumb\n\nbody")
                if text.startswith(breadcrumb):
                    # Extract body after "breadcrumb\n\n"
                    prefix = breadcrumb + "\n\n"
                    if text.startswith(prefix):
                        body = text[len(prefix):]
                    else:
                        body = text[len(breadcrumb):].lstrip()
                    body_texts.append(body)
                else:
                    # Fallback if format is different
                    body_texts.append(text)
        
        # Merge body texts with blank lines
        merged_body = "\n\n".join(body_texts)
        
        # Prepend breadcrumb once to merged body
        merged_text = f"{breadcrumb}\n\n{merged_body}"
        
        # Determine type after merging
        final_type = self.determine_type(merged_text, original_types)
        
        # Count tokens using BGE-M3 tokenizer
        token_count = count_tokens(merged_text)
        
        # Build merged chunk
        merged = {
            "chunk_id": chunks[0].get("chunk_id"),  # Keep first chunk's ID
            "breadcrumb": breadcrumb,
            "text": merged_text,
            "type": final_type,
            "token_count": token_count,
            "page_start": page_start,
            "page_end": page_end,
            "tokenizer_model": get_tokenizer_model_name(),
            # Preserve metadata
            "doc_id": chunks[0].get("doc_id"),
            "source_file": chunks[0].get("source_file"),
            "product": chunks[0].get("product"),
        }
        
        return merged


def group_chunks(chunks: List[Dict]) -> List[Dict]:
    """Main entry point: merge consecutive chunks with same breadcrumb."""
    grouper = ChunkGrouper()
    return grouper.merge_chunks(chunks)
