"""
Post-processing: merge consecutive chunks, handle tables, glossary terms, metadata.
"""

import re
import json
from typing import List, Dict, Any
from uuid import uuid4


class ChunkPostProcessor:
    """Post-process chunks after generation."""
    
    TOKEN_HARD_MAX = 800
    
    @staticmethod
    def chunk_id() -> str:
        """Generate unique chunk ID."""
        return str(uuid4())[:8]
    
    @staticmethod
    def count_tokens(text: str) -> int:
        """Token count: words + 0.3 * punctuation."""
        words = text.split()
        punct = len(re.findall(r"[,;:.!?()]", text))
        return len(words) + int(0.3 * punct)
    
    @staticmethod
    def remove_heading_repeat(text: str, breadcrumb: str) -> str:
        """
        Remove lines that only repeat the heading.
        Preserves the breadcrumb\n\nbody format exactly.
        Only removes duplicate heading lines in the body.
        """
        lines = text.split('\n')
        if not lines:
            return text
        
        # Extract heading text (last component of breadcrumb)
        heading = breadcrumb.split('>')[-1].strip() if breadcrumb else ""
        
        result = []
        kept_prefix = False
        
        # First line is always the breadcrumb prefix - KEEP IT
        if lines and lines[0] == breadcrumb:
            result.append(lines[0])
            kept_prefix = True
            # Always keep the blank line after breadcrumb
            if len(lines) > 1 and lines[1] == "":
                result.append(lines[1])
            # Process remaining lines starting from index 2
            remaining_lines = lines[2:] if len(lines) > 2 else []
        else:
            # Format might be different, process all lines
            remaining_lines = lines
        
        # Process remaining lines: remove only duplicates of heading
        for line in remaining_lines:
            stripped = line.strip()
            # Skip if line is empty or exactly matches the heading
            if stripped and stripped != heading:
                result.append(line)
        
        # Join without stripping so we preserve the breadcrumb\n\nbody format
        return '\n'.join(result)
    
    @staticmethod
    def merge_consecutive(chunks: List[Dict]) -> List[Dict]:
        """Merge consecutive chunks with same breadcrumb."""
        if not chunks:
            return []
        
        merged = []
        current_chunk = None
        current_body_parts = []
        current_breadcrumb = None
        
        for chunk in chunks:
            breadcrumb = chunk.get("breadcrumb", "")
            text = chunk.get("text", "").strip()
            chunk_type = chunk.get("type", "text")
            page = chunk.get("page_start", 1)
            
            if current_chunk is None:
                # First chunk
                current_chunk = {
                    "breadcrumb": breadcrumb,
                    "type": chunk_type,
                    "page_start": page,
                    "page_end": page,
                }
                current_breadcrumb = breadcrumb
                # Extract body (remove breadcrumb prefix if present)
                if text.startswith(breadcrumb + "\n\n"):
                    body = text[len(breadcrumb) + 2:]  # Skip "breadcrumb\n\n"
                else:
                    body = text
                current_body_parts = [body] if body else []
            elif breadcrumb == current_chunk["breadcrumb"] and chunk_type == current_chunk["type"]:
                # Same breadcrumb and type: merge bodies
                if text:
                    # Extract body (remove breadcrumb prefix if present)
                    if text.startswith(breadcrumb + "\n\n"):
                        body = text[len(breadcrumb) + 2:]  # Skip "breadcrumb\n\n"
                    else:
                        body = text
                    if body:
                        current_body_parts.append(body)
                current_chunk["page_end"] = page  # Update end page
            else:
                # Different breadcrumb or type: save current and start new
                if current_body_parts:  # Only save if has text
                    merged_chunk = current_chunk.copy()
                    merged_body = '\n\n'.join(current_body_parts)
                    # Prepend breadcrumb to merged body
                    merged_chunk["text"] = f"{current_breadcrumb}\n\n{merged_body}"
                    merged.append(merged_chunk)
                
                current_chunk = {
                    "breadcrumb": breadcrumb,
                    "type": chunk_type,
                    "page_start": page,
                    "page_end": page,
                }
                current_breadcrumb = breadcrumb
                # Extract body (remove breadcrumb prefix if present)
                if text.startswith(breadcrumb + "\n\n"):
                    body = text[len(breadcrumb) + 2:]  # Skip "breadcrumb\n\n"
                else:
                    body = text
                current_body_parts = [body] if body else []
        
        # Save final chunk
        if current_chunk is not None and current_body_parts:
            merged_chunk = current_chunk.copy()
            merged_body = '\n\n'.join(current_body_parts)
            # Prepend breadcrumb to merged body
            merged_chunk["text"] = f"{current_breadcrumb}\n\n{merged_body}"
            merged.append(merged_chunk)
        
        return merged
    
    @classmethod
    def split_merged_large(cls, chunks: List[Dict]) -> List[Dict]:
        """Split merged chunks over 800 tokens at paragraphs, then sentences if needed."""
        result = []
        
        for chunk in chunks:
            text = chunk.get("text", "")
            breadcrumb = chunk.get("breadcrumb", "")
            chunk_type = chunk.get("type", "text")
            page_start = chunk.get("page_start", 1)
            
            token_count = cls.count_tokens(text)
            
            if token_count <= cls.TOKEN_HARD_MAX:
                # Fits in one chunk
                chunk["token_count"] = token_count
                result.append(chunk)
            else:
                # Split at paragraphs first
                paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
                
                if len(paragraphs) == 1:
                    # Single paragraph: split at sentences directly
                    split_chunks = cls._split_at_sentences(chunk, "", chunk_type)
                    result.extend(split_chunks)
                else:
                    # For exclusions, extract lead-in
                    lead_in = ""
                    if chunk_type == "exclusion" and paragraphs:
                        first = paragraphs[0]
                        if ':' in first:
                            lead_in = first.split(':')[0] + ':'
                    
                    split_chunks = cls._split_at_paragraphs(paragraphs, breadcrumb, chunk_type, page_start, lead_in)
                    
                    # Check if any paragraph chunk is still too large
                    final_chunks = []
                    for chunk_data in split_chunks:
                        if chunk_data.get("token_count", 0) > cls.TOKEN_HARD_MAX:
                            # Need to split this paragraph at sentences
                            sent_chunks = cls._split_at_sentences(chunk_data, lead_in, chunk_type)
                            final_chunks.extend(sent_chunks)
                        else:
                            final_chunks.append(chunk_data)
                    
                    result.extend(final_chunks)
        
        return result
    
    @classmethod
    def _split_at_paragraphs(cls, paragraphs: List[str], breadcrumb: str, chunk_type: str, 
                              page_start: int, lead_in: str = "") -> List[Dict]:
        """Split at paragraph boundaries."""
        chunks = []
        current_parts = []
        current_tokens = 0
        
        for para in paragraphs:
            para_tokens = cls.count_tokens(para)
            
            # Check estimated token count
            if current_parts:
                estimated_joined = cls.count_tokens('\n\n'.join(current_parts + [para]))
            else:
                estimated_joined = para_tokens
            
            if estimated_joined > cls.TOKEN_HARD_MAX:
                # Save current chunk
                if current_parts:
                    body_text = '\n\n'.join(current_parts)
                    # Prepend breadcrumb
                    chunk_text = f"{breadcrumb}\n\n{body_text}"
                    chunks.append({
                        "chunk_id": cls.chunk_id(),
                        "breadcrumb": breadcrumb,
                        "type": chunk_type,
                        "text": chunk_text,
                        "token_count": cls.count_tokens(chunk_text),
                        "page_start": page_start,
                        "page_end": page_start,
                    })
                
                # Start new chunk
                if chunk_type == "exclusion" and lead_in and para != lead_in:
                    current_parts = [lead_in, para]
                    current_tokens = cls.count_tokens(lead_in) + para_tokens
                else:
                    current_parts = [para]
                    current_tokens = para_tokens
            else:
                current_parts.append(para)
                current_tokens += para_tokens
        
        # Save final chunk
        if current_parts:
            body_text = '\n\n'.join(current_parts)
            # Prepend breadcrumb
            chunk_text = f"{breadcrumb}\n\n{body_text}"
            chunks.append({
                "chunk_id": cls.chunk_id(),
                "breadcrumb": breadcrumb,
                "type": chunk_type,
                "text": chunk_text,
                "token_count": cls.count_tokens(chunk_text),
                "page_start": page_start,
                "page_end": page_start,
            })
        
        return chunks
    
    @classmethod
    def _split_at_sentences(cls, chunk_data: Dict, lead_in: str, chunk_type: str) -> List[Dict]:
        """Split a chunk at sentence boundaries."""
        text = chunk_data["text"]
        breadcrumb = chunk_data["breadcrumb"]
        
        # Extract body (remove breadcrumb prefix if present)
        if text.startswith(breadcrumb + "\n\n"):
            body = text[len(breadcrumb) + 2:]  # Skip "breadcrumb\n\n"
        else:
            body = text
        
        # Simple sentence splitting: split on [.!?] followed by space or newline
        sentences = re.split(r'([.!?]+)\s+', body)
        
        # Reconstruct sentences with their punctuation
        reconstructed = []
        for i in range(0, len(sentences) - 1, 2):
            if i + 1 < len(sentences):
                reconstructed.append(sentences[i] + sentences[i + 1])
        if len(sentences) % 2 == 1 and sentences:
            reconstructed.append(sentences[-1])
        
        # Remove empty sentences
        reconstructed = [s.strip() for s in reconstructed if s.strip()]
        
        if not reconstructed:
            # No sentences found, return original chunk
            return [chunk_data]
        
        # Group sentences into chunks
        chunks = []
        current_sents = []
        current_tokens = 0
        
        for sent in reconstructed:
            sent_tokens = cls.count_tokens(sent)
            
            if current_tokens + sent_tokens > cls.TOKEN_HARD_MAX and current_sents:
                # Save current chunk
                body_text = ' '.join(current_sents)
                # Prepend breadcrumb
                chunk_text = f"{breadcrumb}\n\n{body_text}"
                chunks.append({
                    "chunk_id": cls.chunk_id(),
                    "breadcrumb": breadcrumb,
                    "type": chunk_data["type"],
                    "text": chunk_text,
                    "token_count": cls.count_tokens(chunk_text),
                    "page_start": chunk_data["page_start"],
                    "page_end": chunk_data["page_end"],
                })
                
                # Start new chunk
                if chunk_type == "exclusion" and lead_in:
                    current_sents = [lead_in, sent]
                    current_tokens = cls.count_tokens(lead_in) + sent_tokens
                else:
                    current_sents = [sent]
                    current_tokens = sent_tokens
            else:
                current_sents.append(sent)
                current_tokens += sent_tokens
        
        # Save final chunk
        if current_sents:
            body_text = ' '.join(current_sents)
            # Prepend breadcrumb
            chunk_text = f"{breadcrumb}\n\n{body_text}"
            chunks.append({
                "chunk_id": cls.chunk_id(),
                "breadcrumb": breadcrumb,
                "type": chunk_data["type"],
                "text": chunk_text,
                "token_count": cls.count_tokens(chunk_text),
                "page_start": chunk_data["page_start"],
                "page_end": chunk_data["page_end"],
            })
        
        return chunks if chunks else [chunk_data]
    
    @staticmethod
    def handle_glossary(chunks: List[Dict]) -> List[Dict]:
        """
        Under Glossaire, set type=definition and extract term from breadcrumb.
        """
        for chunk in chunks:
            breadcrumb = chunk.get("breadcrumb", "")
            
            if "glossaire" in breadcrumb.lower():
                chunk["type"] = "definition"
                
                # Extract term from breadcrumb (last part after >)
                parts = breadcrumb.split('>')
                if len(parts) >= 2:
                    term = parts[-1].strip()
                    chunk["term"] = term
                elif len(parts) == 1:
                    # Just "Glossaire", try to extract from text
                    text = chunk.get("text", "")
                    lines = text.split('\n')
                    if lines and lines[0].strip():
                        chunk["term"] = lines[0].strip()
        
        return chunks
    
    @staticmethod
    def add_metadata(chunks: List[Dict], doc_id: str, source_file: str, product: str) -> List[Dict]:
        """Add missing metadata fields to all chunks."""
        for chunk in chunks:
            if "chunk_id" not in chunk:
                chunk["chunk_id"] = str(uuid4())[:8]
            
            chunk["doc_id"] = doc_id
            chunk["source_file"] = source_file
            chunk["product"] = product
            chunk["tokenizer_model"] = "generic-simple"
            
            # Ensure page fields exist
            if "page_start" not in chunk:
                chunk["page_start"] = 1
            if "page_end" not in chunk:
                chunk["page_end"] = chunk.get("page_start", 1)
        
        return chunks
    
    @classmethod
    def postprocess(cls, chunks: List[Dict], doc_id: str, source_file: str, product: str) -> List[Dict]:
        """
        Apply all post-processing steps:
        1. Remove heading repeats
        2. Merge consecutive with same breadcrumb (removes empty chunks)
        3. Split large merged chunks (>800 tokens)
        4. Handle glossary terms
        5. Add metadata
        """
        # Step 1-2: Remove heading repeats and merge
        for chunk in chunks:
            breadcrumb = chunk.get("breadcrumb", "")
            text = chunk.get("text", "")
            # Remove lines that are just the breadcrumb
            text = cls.remove_heading_repeat(text, breadcrumb)
            chunk["text"] = text
        
        merged = cls.merge_consecutive(chunks)
        
        # Step 3: Split large merged
        split = cls.split_merged_large(merged)
        
        # Verify no chunks over 800
        over_800 = len([c for c in split if c.get("token_count", 0) > 800])
        if over_800 > 0:
            # Debug: show the chunks that are over 800
            large_chunks = [c for c in split if c.get("token_count", 0) > 800]
            print(f"[WARNING] {over_800} chunks over 800 after split:")
            for c in large_chunks[:3]:
                print(f"  - {c['breadcrumb'][:60]}: {c['token_count']} tokens")
        
        # Step 4: Handle glossary
        glossary_handled = cls.handle_glossary(split)
        
        # Step 5: Add metadata
        with_metadata = cls.add_metadata(glossary_handled, doc_id, source_file, product)
        
        return with_metadata


def postprocess_chunks(chunks: List[Dict], doc_id: str, source_file: str, product: str) -> List[Dict]:
    """Main entry point."""
    processor = ChunkPostProcessor()
    return processor.postprocess(chunks, doc_id, source_file, product)
