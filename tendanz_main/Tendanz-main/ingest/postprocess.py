"""
Post-processing: Add metadata only, minimal splitting (plan.md approach).
Per plan: Only split over 800 tokens at paragraphs/sentences. Don't over-merge.
"""

import re
import json
from typing import List, Dict, Any
from uuid import uuid4

from tokenizer import count_tokens, get_tokenizer_model_name


def postprocess_chunks(chunks: List[Dict], doc_id: str, source_file: str, product: str) -> List[Dict]:
    """
    Post-process chunks: add metadata, minimal splitting.
    
    Args:
        chunks: Chunks from grouping stage
        doc_id: Document ID
        source_file: Source PDF filename
        product: Product type
    
    Returns:
        Final chunks ready for LLM ingestion
    """
    result = []
    
    for chunk in chunks:
        # Add metadata
        final_chunk = {
            "chunk_id": chunk.get("chunk_id", str(uuid4())[:8]),
            "doc_id": doc_id,
            "source_file": source_file,
            "product": product,
            "type": chunk.get("type", "text"),
            "breadcrumb": chunk.get("breadcrumb", ""),
            "text": chunk.get("text", ""),
            "token_count": count_tokens(chunk.get("text", "")),
            "page_start": chunk.get("page_start", 1),
            "page_end": chunk.get("page_end", 1),
            "tokenizer_model": get_tokenizer_model_name(),
        }
        
        # Check if oversized
        if final_chunk["token_count"] > 800:
            # Split at paragraphs, then sentences if needed
            split_chunks = _split_oversized_chunk(final_chunk, doc_id, source_file, product)
            result.extend(split_chunks)
        else:
            result.append(final_chunk)
    
    return result


def _split_oversized_chunk(chunk: Dict, doc_id: str, source_file: str, product: str) -> List[Dict]:
    """Split chunk over 800 tokens at paragraphs, then sentences."""
    result = []
    text = chunk.get("text", "")
    breadcrumb = chunk.get("breadcrumb", "")
    page = chunk.get("page_start", 1)
    chunk_type = chunk.get("type", "text")
    
    # Split on empty lines (paragraphs)
    paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
    
    current_parts = []
    current_tokens = 0
    
    for para in paragraphs:
        para_tokens = count_tokens(para)
        
        if current_tokens + para_tokens > 800:
            if current_parts:
                # Save current chunk
                chunk_text = f"{breadcrumb}\n\n" + '\n\n'.join(current_parts)
                result.append({
                    "chunk_id": chunk.get("chunk_id", str(uuid4())[:8]),
                    "doc_id": doc_id,
                    "source_file": source_file,
                    "product": product,
                    "type": chunk_type,
                    "breadcrumb": breadcrumb,
                    "text": chunk_text,
                    "token_count": count_tokens(chunk_text),
                    "page_start": page,
                    "page_end": page,
                    "tokenizer_model": get_tokenizer_model_name(),
                })
            
            # If paragraph itself is huge, split at sentences
            if para_tokens > 800:
                sentences = re.split(r'([.!?])\s+', para)
                sent_groups = []
                group_text = ""
                
                for i in range(0, len(sentences) - 1, 2):
                    sent = sentences[i].strip()
                    if i + 1 < len(sentences):
                        sent += sentences[i + 1]
                    if not sent:
                        continue
                    
                    if count_tokens(group_text + " " + sent) > 800:
                        if group_text:
                            chunk_text = f"{breadcrumb}\n\n{group_text}"
                            result.append({
                                "chunk_id": chunk.get("chunk_id", str(uuid4())[:8]),
                                "doc_id": doc_id,
                                "source_file": source_file,
                                "product": product,
                                "type": chunk_type,
                                "breadcrumb": breadcrumb,
                                "text": chunk_text,
                                "token_count": count_tokens(chunk_text),
                                "page_start": page,
                                "page_end": page,
                                "tokenizer_model": get_tokenizer_model_name(),
                            })
                        group_text = sent
                    else:
                        group_text += (" " if group_text else "") + sent
                
                if group_text:
                    chunk_text = f"{breadcrumb}\n\n{group_text}"
                    result.append({
                        "chunk_id": chunk.get("chunk_id", str(uuid4())[:8]),
                        "doc_id": doc_id,
                        "source_file": source_file,
                        "product": product,
                        "type": chunk_type,
                        "breadcrumb": breadcrumb,
                        "text": chunk_text,
                        "token_count": count_tokens(chunk_text),
                        "page_start": page,
                        "page_end": page,
                        "tokenizer_model": get_tokenizer_model_name(),
                    })
            else:
                # Paragraph fits in a chunk
                current_parts = [para]
                current_tokens = para_tokens
        else:
            current_parts.append(para)
            current_tokens += para_tokens
    
    # Save final chunk
    if current_parts:
        chunk_text = f"{breadcrumb}\n\n" + '\n\n'.join(current_parts)
        result.append({
            "chunk_id": chunk.get("chunk_id", str(uuid4())[:8]),
            "doc_id": doc_id,
            "source_file": source_file,
            "product": product,
            "type": chunk_type,
            "breadcrumb": breadcrumb,
            "text": chunk_text,
            "token_count": count_tokens(chunk_text),
            "page_start": page,
            "page_end": page,
            "tokenizer_model": get_tokenizer_model_name(),
        })
    
    return result if result else [chunk]
