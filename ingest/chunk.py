"""
Step 5: Chunking
Splits elements into chunks of 300-600 tokens (max 800).
Uses generic token counting for MVP.
Handles tables, exclusions, definitions specially.
"""

import re
from typing import List, Dict, Any, Optional
from uuid import uuid4


class SimpleTokenizer:
    """
    Simple generic tokenizer for MVP.
    Counts tokens as: words + 0.3 * punctuation.
    Will be replaced with embedding model's tokenizer in embedding stage.
    """
    
    @staticmethod
    def count_tokens(text: str) -> int:
        """Rough token count for MVP."""
        # Split on whitespace
        words = text.split()
        
        # Count punctuation roughly as 0.3 tokens each
        punct_count = len(re.findall(r"[,;:.!?()]", text))
        
        return len(words) + int(0.3 * punct_count)
    
    @staticmethod
    def estimate_tokens_from_text(text: str) -> int:
        """Estimate tokens from text length."""
        # Rough heuristic: 1 token ≈ 4 characters
        return max(1, len(text.strip()) // 4)


class ChunkBuilder:
    """Build chunks from structured elements."""
    
    TOKEN_TARGET_MIN = 300
    TOKEN_TARGET_MAX = 600
    TOKEN_HARD_MAX = 800
    OVERLAP_PERCENT = 0.15  # 15% overlap for split chunks
    
    def __init__(self):
        self.tokenizer = SimpleTokenizer()
    
    def chunk_id(self) -> str:
        """Generate unique chunk ID."""
        return str(uuid4())[:8]
    
    def count_tokens(self, text: str) -> int:
        """Count tokens using generic tokenizer."""
        return self.tokenizer.count_tokens(text)
    
    def chunk_table(self, elem: Dict) -> List[Dict]:
        """
        Chunk a table row-by-row.
        Each row becomes a chunk with headers and row group labels repeated.
        """
        chunks = []
        table = elem.get("table", [])
        
        if not table:
            return []
        
        # Assume first row is headers
        headers = table[0] if table else []
        rows = table[1:] if len(table) > 1 else []
        
        for row in rows:
            # Format: "Header1 | Header2 | ...\nValue1 | Value2 | ..."
            header_line = " | ".join(headers)
            row_line = " | ".join(str(cell) for cell in row)
            
            # Prefix with breadcrumb
            breadcrumb = elem.get("breadcrumb", "")
            chunk_text = f"{breadcrumb}\n{header_line}\n{row_line}"
            
            chunk = {
                "chunk_id": self.chunk_id(),
                "doc_id": elem.get("doc_id", ""),
                "source_file": elem.get("source_file", ""),
                "product": elem.get("product", ""),
                "type": "table",
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "page_start": elem.get("page", 0),
                "page_end": elem.get("page", 0),
                "parent_id": elem.get("parent_id", ""),
                "token_count": self.count_tokens(chunk_text),
            }
            
            chunks.append(chunk)
        
        return chunks
    
    def chunk_definition(self, elem: Dict) -> List[Dict]:
        """
        One chunk per definition (term).
        Term stored in metadata.
        """
        text = elem.get("text", "")
        breadcrumb = elem.get("breadcrumb", "")
        
        # Extract term (usually first line or before colon)
        term = text.split("\n")[0].split(":")[0].strip()
        
        chunk_text = f"{breadcrumb}\n{text}"
        
        chunk = {
            "chunk_id": self.chunk_id(),
            "doc_id": elem.get("doc_id", ""),
            "source_file": elem.get("source_file", ""),
            "product": elem.get("product", ""),
            "type": "definition",
            "breadcrumb": breadcrumb,
            "term": term,
            "text": chunk_text,
            "page_start": elem.get("page", 0),
            "page_end": elem.get("page", 0),
            "parent_id": elem.get("parent_id", ""),
            "token_count": self.count_tokens(chunk_text),
        }
        
        return [chunk]
    
    def chunk_exclusion(self, elem: Dict) -> List[Dict]:
        """
        Chunk exclusion section.
        Repeat lead-in in every split piece.
        """
        text = elem.get("text", "")
        breadcrumb = elem.get("breadcrumb", "")
        
        # Extract lead-in (usually first sentence ending with colon or similar)
        lead_in = ""
        lines = text.split("\n")
        for i, line in enumerate(lines):
            if ":" in line or i == 0:
                lead_in = line
                break
        
        # If text is small enough, return as single chunk
        chunk_text = f"{breadcrumb}\n{text}"
        token_count = self.count_tokens(chunk_text)
        
        if token_count <= self.TOKEN_HARD_MAX:
            return [{
                "chunk_id": self.chunk_id(),
                "doc_id": elem.get("doc_id", ""),
                "source_file": elem.get("source_file", ""),
                "product": elem.get("product", ""),
                "type": "exclusion",
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "page_start": elem.get("page", 0),
                "page_end": elem.get("page", 0),
                "parent_id": elem.get("parent_id", ""),
                "token_count": token_count,
            }]
        
        # Otherwise split with lead-in repeated
        chunks = []
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        
        current_chunk_parts = [lead_in] if lead_in else []
        current_tokens = self.count_tokens(lead_in)
        
        for para in paragraphs:
            para_tokens = self.count_tokens(para)
            
            if current_tokens + para_tokens > self.TOKEN_HARD_MAX:
                # Save current chunk
                if current_chunk_parts:
                    chunk_text = f"{breadcrumb}\n" + "\n\n".join(current_chunk_parts)
                    chunks.append({
                        "chunk_id": self.chunk_id(),
                        "doc_id": elem.get("doc_id", ""),
                        "source_file": elem.get("source_file", ""),
                        "product": elem.get("product", ""),
                        "type": "exclusion",
                        "breadcrumb": breadcrumb,
                        "text": chunk_text,
                        "page_start": elem.get("page", 0),
                        "page_end": elem.get("page", 0),
                        "parent_id": elem.get("parent_id", ""),
                        "token_count": self.count_tokens(chunk_text),
                    })
                
                # Start new chunk with lead-in again
                current_chunk_parts = [lead_in] if lead_in else []
                current_tokens = self.count_tokens(lead_in)
            
            current_chunk_parts.append(para)
            current_tokens += para_tokens
        
        # Save final chunk
        if current_chunk_parts:
            chunk_text = f"{breadcrumb}\n" + "\n\n".join(current_chunk_parts)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "doc_id": elem.get("doc_id", ""),
                "source_file": elem.get("source_file", ""),
                "product": elem.get("product", ""),
                "type": "exclusion",
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "page_start": elem.get("page", 0),
                "page_end": elem.get("page", 0),
                "parent_id": elem.get("parent_id", ""),
                "token_count": self.count_tokens(chunk_text),
            })
        
        return chunks
    
    def chunk_text(self, elem: Dict) -> List[Dict]:
        """
        Chunk regular text.
        Target 300-600 tokens, max 800.
        Split between paragraphs or list items with overlap if needed.
        """
        text = elem.get("text", "")
        breadcrumb = elem.get("breadcrumb", "")
        
        chunk_text = f"{breadcrumb}\n{text}"
        token_count = self.count_tokens(chunk_text)
        
        # If fits in one chunk, return it
        if token_count <= self.TOKEN_HARD_MAX:
            return [{
                "chunk_id": self.chunk_id(),
                "doc_id": elem.get("doc_id", ""),
                "source_file": elem.get("source_file", ""),
                "product": elem.get("product", ""),
                "type": "text",
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "page_start": elem.get("page", 0),
                "page_end": elem.get("page", 0),
                "parent_id": elem.get("parent_id", ""),
                "token_count": token_count,
            }]
        
        # Split between paragraphs
        chunks = []
        paragraphs = [p.strip() for p in text.split("\n\n") if p.strip()]
        
        current_chunk_parts = []
        current_tokens = 0
        
        for i, para in enumerate(paragraphs):
            para_tokens = self.count_tokens(para)
            
            if current_tokens + para_tokens > self.TOKEN_HARD_MAX:
                # Save current chunk if not empty
                if current_chunk_parts:
                    chunk_text_i = f"{breadcrumb}\n" + "\n\n".join(current_chunk_parts)
                    chunks.append({
                        "chunk_id": self.chunk_id(),
                        "doc_id": elem.get("doc_id", ""),
                        "source_file": elem.get("source_file", ""),
                        "product": elem.get("product", ""),
                        "type": "text",
                        "breadcrumb": breadcrumb,
                        "text": chunk_text_i,
                        "page_start": elem.get("page", 0),
                        "page_end": elem.get("page", 0),
                        "parent_id": elem.get("parent_id", ""),
                        "token_count": self.count_tokens(chunk_text_i),
                    })
                
                # Start new chunk (with ~15% overlap from last para if present)
                current_chunk_parts = [para]
                current_tokens = para_tokens
            else:
                current_chunk_parts.append(para)
                current_tokens += para_tokens
        
        # Save final chunk
        if current_chunk_parts:
            chunk_text_f = f"{breadcrumb}\n" + "\n\n".join(current_chunk_parts)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "doc_id": elem.get("doc_id", ""),
                "source_file": elem.get("source_file", ""),
                "product": elem.get("product", ""),
                "type": "text",
                "breadcrumb": breadcrumb,
                "text": chunk_text_f,
                "page_start": elem.get("page", 0),
                "page_end": elem.get("page", 0),
                "parent_id": elem.get("parent_id", ""),
                "token_count": self.count_tokens(chunk_text_f),
            })
        
        return chunks
    
    def chunk_element(self, elem: Dict) -> List[Dict]:
        """
        Route element to appropriate chunking function.
        """
        elem_type = elem.get("type", "text")
        section_tag = elem.get("section_tag", "text")
        
        if elem_type == "table" or "table" in elem:
            return self.chunk_table(elem)
        
        if section_tag == "definition":
            return self.chunk_definition(elem)
        
        if section_tag == "exclusion" or section_tag == "common_exclusion":
            return self.chunk_exclusion(elem)
        
        return self.chunk_text(elem)
    
    def chunk_all_elements(self, elements: List[Dict]) -> List[Dict]:
        """
        Chunk all elements in a document.
        """
        all_chunks = []
        for elem in elements:
            chunks = self.chunk_element(elem)
            all_chunks.extend(chunks)
        
        return all_chunks


def chunk_structured_doc(structured_doc: Dict) -> List[Dict]:
    """
    Convert structured document to chunks.
    Returns list of chunks ready for embedding.
    """
    builder = ChunkBuilder()
    elements = structured_doc.get("elements", [])
    
    # Add doc metadata to each element
    for elem in elements:
        if "doc_id" not in elem:
            elem["doc_id"] = structured_doc.get("doc_id", "")
        if "source_file" not in elem:
            elem["source_file"] = structured_doc.get("source_file", "")
        if "product" not in elem:
            elem["product"] = structured_doc.get("product", "")
    
    chunks = builder.chunk_all_elements(elements)
    return chunks


if __name__ == "__main__":
    # Test
    test_elem = {
        "type": "text",
        "text": "Article 1. This is a long article with multiple paragraphs.\n\nParagraph 2 here.\n\nParagraph 3.",
        "page": 5,
        "breadcrumb": "MRH > Garanties",
        "doc_id": "test123",
        "source_file": "test.pdf",
        "product": "MRH",
        "section_tag": "text",
        "parent_id": "parent1",
    }
    
    builder = ChunkBuilder()
    chunks = builder.chunk_element(test_elem)
    
    for chunk in chunks:
        print(f"Chunk {chunk['chunk_id']}: {chunk['token_count']} tokens")
        print(f"  Text: {chunk['text'][:60]}...")
        print()
