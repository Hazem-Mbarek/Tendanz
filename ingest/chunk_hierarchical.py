"""
Hierarchical chunking following fix.md principles:
- One section = one chunk
- Accurate heading levels (not just level 2)
- Clear breadcrumb hierarchy
- Split only above 800 tokens
"""

import re
import html
from typing import List, Dict, Any, Tuple, Optional
from uuid import uuid4

from tokenizer import count_tokens, get_tokenizer_model_name


class HierarchicalChunker:
    """Create hierarchical chunks with accurate nesting."""
    
    TOKEN_HARD_MAX = 800
    
    def __init__(self):
        self.chunk_counter = 0
    
    def chunk_id(self) -> str:
        """Generate unique chunk ID."""
        return str(uuid4())[:8]
    
    @staticmethod
    def clean_text(text: str) -> str:
        """Decode HTML entities, remove control chars, clean up formatting, strip leading >."""
        # Decode all HTML entities (&gt;, &lt;, &nbsp;, etc.)
        text = html.unescape(text)
        # Remove image placeholders
        text = re.sub(r'<!-- image -->', '', text)
        # Remove control characters (keep newlines and tabs)
        text = ''.join(c for c in text if ord(c) >= 32 or c in '\n\t')
        # Remove escaped underscores
        text = text.replace('\\_', '_')
        # Clean up excessive whitespace
        text = re.sub(r'\n\s*\n', '\n\n', text)  # Normalize double newlines
        
        # Strip leading > from each line
        lines = text.split('\n')
        cleaned_lines = []
        for line in lines:
            stripped = line.lstrip()
            if stripped.startswith('>'):
                stripped = stripped[1:].lstrip()
            cleaned_lines.append(stripped)
        
        text = '\n'.join(cleaned_lines)
        
        return text.strip()
    
    @staticmethod
    def _is_table(text: str) -> bool:
        """Check if text looks like a table (multiple pipe-delimited lines)."""
        lines = text.split('\n')
        pipe_lines = [l for l in lines if '|' in l]
        return len(pipe_lines) >= 2
    
    @staticmethod
    def _format_table(text: str) -> str:
        """Convert pipe-delimited table to compact column:value format."""
        lines = text.split('\n')
        
        # Find header row (first row with |)
        header_line = None
        data_start = 0
        for i, line in enumerate(lines):
            if '|' in line:
                header_line = line
                data_start = i
                break
        
        if not header_line:
            return text  # Not a table
        
        # Parse headers
        headers = [h.strip().rstrip(':') for h in header_line.split('|')]
        headers = [h for h in headers if h and h != '---']
        
        # Format rows as column:value
        formatted = []
        for line in lines[data_start + 1:]:
            if '|' not in line or line.strip().startswith('---'):
                continue
            
            values = [v.strip() for v in line.split('|')]
            row_items = []
            
            for h, v in zip(headers, values):
                if v and v != '---' and v.strip('.') != '':
                    row_items.append(f"{h}: {v}")
            
            if row_items:
                formatted.append(' | '.join(row_items))
        
        return '\n'.join(formatted) if formatted else text
    
    def chunk_elements(self, elements: List[Dict]) -> List[Dict]:
        """
        Convert elements to hierarchical chunks.
        
        Args:
            elements: Parsed elements (from pipeline structure step)
        
        Returns:
            List of chunks with proper hierarchy and page numbers
        """
        chunks = []
        heading_stack = []  # (level, text)
        
        for elem in elements:
            text = elem.get("text", "").strip()
            elem_level = elem.get("level", 4)  # 4 = content
            page = elem.get("page", 1)  # Use actual page number
            
            # Skip elements with no text AND no table
            if not text and not elem.get("table_cells"):
                continue
            
            # Check if this is a heading (level 1-3)
            is_heading = elem_level <= 3
            
            # Update heading stack
            if is_heading:
                heading_stack = [(lv, txt) for lv, txt in heading_stack if lv < elem_level]
                heading_stack.append((elem_level, text))
            
            # Build breadcrumb
            breadcrumb = ' > '.join([txt for lv, txt in heading_stack]) if heading_stack else "Document"
            
            # Type detection
            chunk_type = elem.get("section_tag", "text")
            
            # Handle tables
            if elem.get("table_cells"):
                # Format table from cells
                body_text = self._format_table_from_cells(elem.get("table_cells", []))
                chunk_type = "table"
                # Get page from table cells if available
                table_cells = elem.get("table_cells", [])
                if table_cells:
                    cell_pages = [c.get("page", page) for c in table_cells if c.get("page")]
                    if cell_pages:
                        page = min(cell_pages)  # Use first page of table
            else:
                # Clean HTML entities and formatting
                body_text = self.clean_text(text)
                
                # Check if text is a table (contains pipe-delimited lines)
                if self._is_table(body_text):
                    # Format table compactly
                    body_text = self._format_table(body_text)
                    chunk_type = "table"
            
            # Build chunk text: breadcrumb + blank line + body
            chunk_text = f"{breadcrumb}\n\n{body_text}"
            token_count = count_tokens(chunk_text)
            
            # Split if needed (over 800 tokens)
            if token_count <= self.TOKEN_HARD_MAX:
                chunks.append({
                    "chunk_id": self.chunk_id(),
                    "type": chunk_type,
                    "breadcrumb": breadcrumb,
                    "text": chunk_text,
                    "token_count": token_count,
                    "page_start": page,
                    "page_end": page,
                    "tokenizer_model": get_tokenizer_model_name(),
                })
            else:
                # For tables, split by rows; for text, split at sentences
                if chunk_type == "table":
                    sub_chunks = self._split_table_chunk(breadcrumb, body_text, page)
                else:
                    sub_chunks = self._split_large_chunk(breadcrumb, body_text, chunk_type, page)
                chunks.extend(sub_chunks)
        
        return chunks
    
    def _split_large_chunk(self, breadcrumb: str, text: str, chunk_type: str, page: int) -> List[Dict]:
        """
        Split chunk at paragraphs first, then sentences if still over 800 tokens.
        """
        chunks = []
        paragraphs = [p.strip() for p in text.split('\n\n') if p.strip()]
        
        current_parts = []
        current_tokens = 0
        
        for para in paragraphs:
            para_tokens = self.count_tokens(para)
            
            if current_tokens + para_tokens > self.TOKEN_HARD_MAX:
                # Save current chunk if not empty
                if current_parts:
                    chunk_text = f"{breadcrumb}\n" + '\n\n'.join(current_parts)
                    chunks.append({
                        "chunk_id": self.chunk_id(),
                        "type": chunk_type,
                        "breadcrumb": breadcrumb,
                        "text": chunk_text,
                        "token_count": self.count_tokens(chunk_text),
                        "page_start": page,
                        "page_end": page,
                    })
                
                # If paragraph itself is huge, split at sentences
                if para_tokens > self.TOKEN_HARD_MAX:
                    sentences = self._split_sentences(para)
                    sentence_groups = []
                    group_tokens = 0
                    
                    for sent in sentences:
                        sent_tokens = self.count_tokens(sent)
                        if group_tokens + sent_tokens > self.TOKEN_HARD_MAX:
                            if sentence_groups:
                                chunk_text = f"{breadcrumb}\n" + ' '.join(sentence_groups)
                                chunks.append({
                                    "chunk_id": self.chunk_id(),
                                    "type": chunk_type,
                                    "breadcrumb": breadcrumb,
                                    "text": chunk_text,
                                    "token_count": self.count_tokens(chunk_text),
                                    "page_start": page,
                                    "page_end": page,
                                })
                            sentence_groups = [sent]
                            group_tokens = sent_tokens
                        else:
                            sentence_groups.append(sent)
                            group_tokens += sent_tokens
                    
                    if sentence_groups:
                        chunk_text = f"{breadcrumb}\n" + ' '.join(sentence_groups)
                        chunks.append({
                            "chunk_id": self.chunk_id(),
                            "type": chunk_type,
                            "breadcrumb": breadcrumb,
                            "text": chunk_text,
                            "token_count": self.count_tokens(chunk_text),
                            "page_start": page,
                            "page_end": page,
                        })
                    
                    current_parts = []
                    current_tokens = 0
                else:
                    # Paragraph fits in new chunk
                    current_parts = [para]
                    current_tokens = para_tokens
            else:
                current_parts.append(para)
                current_tokens += para_tokens
        
        # Save final chunk
        if current_parts:
            chunk_text = f"{breadcrumb}\n" + '\n\n'.join(current_parts)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "type": chunk_type,
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "token_count": self.count_tokens(chunk_text),
                "page_start": page,
                "page_end": page,
            })
        
        return chunks
    
    @staticmethod
    def _split_sentences(text: str) -> List[str]:
        """Split text at sentence boundaries (., !, ?)."""
        # Split on sentence-ending punctuation
        sentences = re.split(r'([.!?])\s+', text)
        
        # Reconstruct sentences with their punctuation
        result = []
        for i in range(0, len(sentences) - 1, 2):
            sent = sentences[i].strip()
            if i + 1 < len(sentences):
                sent += sentences[i + 1]
            if sent:
                result.append(sent)
        
        # Handle any remaining text
        if len(sentences) % 2 == 1 and sentences[-1].strip():
            result.append(sentences[-1].strip())
        
        return result if result else [text]
    
    def _split_table_chunk(self, breadcrumb: str, text: str, page: int) -> List[Dict]:
        """Split table chunk by rows if over 800 tokens."""
        chunks = []
        rows = [r.strip() for r in text.split('\n') if r.strip()]
        
        current_rows = []
        current_tokens = 0
        
        for row in rows:
            row_tokens = self.count_tokens(row)
            
            if current_tokens + row_tokens > self.TOKEN_HARD_MAX:
                if current_rows:
                    chunk_text = f"{breadcrumb}\n" + '\n'.join(current_rows)
                    chunks.append({
                        "chunk_id": self.chunk_id(),
                        "type": "table",
                        "breadcrumb": breadcrumb,
                        "text": chunk_text,
                        "token_count": self.count_tokens(chunk_text),
                        "page_start": page,
                        "page_end": page,
                    })
                
                current_rows = [row]
                current_tokens = row_tokens
            else:
                current_rows.append(row)
                current_tokens += row_tokens
        
        # Final chunk
        if current_rows:
            chunk_text = f"{breadcrumb}\n" + '\n'.join(current_rows)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "type": "table",
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "token_count": self.count_tokens(chunk_text),
                "page_start": page,
                "page_end": page,
            })
        
        return chunks
    
    def _format_table_from_cells(self, cells: List[Dict]) -> str:
        """
        Format table from Docling cells into compact rows.
        Each row: "cell | cell | cell"
        Only use first row as headers if cells are truly different (not just numeric/letter variation).
        """
        if not cells:
            return "[Empty table]"
        
        # Build a grid from cells
        max_row = max([c.get("row", 0) for c in cells] + [0])
        max_col = max([c.get("col", 0) for c in cells] + [0])
        
        grid = [[{} for _ in range(max_col + 1)] for _ in range(max_row + 1)]
        col_headers = {}
        
        # Place cells in grid
        for cell in cells:
            row = cell.get("row", 0)
            col = cell.get("col", 0)
            if row <= max_row and col <= max_col:
                grid[row][col] = cell
                if cell.get("column_header"):
                    col_headers[col] = cell.get("text", "")
        
        # Normalize text for header comparison (remove digits and single letters)
        def normalize_for_comparison(text: str) -> str:
            """Remove digits and single letters for comparison."""
            return ''.join(c for c in text if not c.isdigit() and not (len(c) == 1 and c.isalpha()))
        
        # Check if first row looks like headers by comparing with second row
        is_header_row = False
        if len(grid) > 1:
            is_header_row = True
            first_row_cells = grid[0]
            second_row_cells = grid[1]
            
            # Check each column
            for col_idx in range(len(first_row_cells)):
                first_cell = first_row_cells[col_idx]
                second_cell = second_row_cells[col_idx]
                
                first_text = first_cell.get("text", "").strip()
                second_text = second_cell.get("text", "").strip()
                
                if first_text and second_text:
                    # Normalize both and compare
                    norm_first = normalize_for_comparison(first_text)
                    norm_second = normalize_for_comparison(second_text)
                    
                    # If normalized versions are the same, they're not headers
                    if norm_first and norm_second and norm_first == norm_second:
                        is_header_row = False
                        break
                    
                    # If first row contains currency indicators, it's data not headers
                    if any(curr in first_text.lower() for curr in ['euro', 'franc', 'dollar', '$', '€', '₹', '¥', 'pounds', '£']):
                        is_header_row = False
                        break
        
        # Format rows
        rows = []
        start_row = 1 if is_header_row else 0
        
        for row_idx in range(start_row, len(grid)):
            row_cells = grid[row_idx]
            
            # Build row string
            row_parts = []
            for col_idx, cell in enumerate(row_cells):
                if not cell or not cell.get("text"):
                    continue
                
                cell_text = cell.get("text", "").strip()
                
                # Use header name if available and row is header
                if is_header_row and col_idx in col_headers:
                    # Format as "header: value" only if we're using headers
                    row_parts.append(f"{col_headers[col_idx]}: {cell_text}")
                else:
                    # Plain format: just the cell text
                    row_parts.append(cell_text)
            
            if row_parts:
                rows.append(" | ".join(row_parts))
        
        return "\n".join(rows) if rows else "[Empty table]"
    
    def _split_large_chunk(self, breadcrumb: str, body_text: str, chunk_type: str, page: int) -> List[Dict]:
        """
        Split a large chunk (>800 tokens) at paragraph or sentence boundaries.
        Repeat exclusion lead-in in each piece if applicable.
        """
        # Split at paragraphs first
        paragraphs = [p.strip() for p in body_text.split('\n\n') if p.strip()]
        
        if not paragraphs:
            # Single line, can't split
            return [{
                "chunk_id": self.chunk_id(),
                "breadcrumb": breadcrumb,
                "text": f"{breadcrumb}\n\n{body_text}",
                "type": chunk_type,
                "token_count": count_tokens(f"{breadcrumb}\n\n{body_text}"),
                "page_start": page,
                "page_end": page,
                "tokenizer_model": get_tokenizer_model_name(),
            }]
        
        # Extract exclusion lead-in if applicable
        exclusion_lead_in = ""
        if chunk_type == "exclusion" and paragraphs:
            first = paragraphs[0]
            if ':' in first:
                parts = first.split(':', 1)
                exclusion_lead_in = parts[0] + ":"
        
        # Group paragraphs into chunks
        chunks = []
        current_paras = []
        current_tokens = 0
        
        for para in paragraphs:
            # Estimate tokens for this paragraph
            para_tokens = count_tokens(para)
            
            # Check if adding this paragraph would exceed limit
            # Account for breadcrumb and separators
            test_text = f"{breadcrumb}\n\n" + "\n\n".join(current_paras + [para])
            test_tokens = count_tokens(test_text)
            
            if test_tokens > self.TOKEN_HARD_MAX and current_paras:
                # Save current chunk
                chunk_text = f"{breadcrumb}\n\n" + "\n\n".join(current_paras)
                chunks.append({
                    "chunk_id": self.chunk_id(),
                    "breadcrumb": breadcrumb,
                    "text": chunk_text,
                    "type": chunk_type,
                    "token_count": count_tokens(chunk_text),
                    "page_start": page,
                    "page_end": page,
                    "tokenizer_model": get_tokenizer_model_name(),
                })
                
                # Start new chunk
                if exclusion_lead_in and para != exclusion_lead_in:
                    current_paras = [exclusion_lead_in, para]
                else:
                    current_paras = [para]
            else:
                current_paras.append(para)
        
        # Save final chunk
        if current_paras:
            chunk_text = f"{breadcrumb}\n\n" + "\n\n".join(current_paras)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "type": chunk_type,
                "token_count": count_tokens(chunk_text),
                "page_start": page,
                "page_end": page,
                "tokenizer_model": get_tokenizer_model_name(),
            })
        
        return chunks
    
    def _split_table_chunk(self, breadcrumb: str, body_text: str, page: int) -> List[Dict]:
        """Split table chunk at rows if >800 tokens."""
        rows = body_text.split('\n')
        if not rows:
            return [{
                "chunk_id": self.chunk_id(),
                "breadcrumb": breadcrumb,
                "text": f"{breadcrumb}\n\n{body_text}",
                "type": "table",
                "token_count": count_tokens(f"{breadcrumb}\n\n{body_text}"),
                "page_start": page,
                "page_end": page,
                "tokenizer_model": get_tokenizer_model_name(),
            }]
        
        chunks = []
        current_rows = []
        
        for row in rows:
            test_text = f"{breadcrumb}\n\n" + "\n".join(current_rows + [row])
            if count_tokens(test_text) > self.TOKEN_HARD_MAX and current_rows:
                # Save current chunk
                chunk_text = f"{breadcrumb}\n\n" + "\n".join(current_rows)
                chunks.append({
                    "chunk_id": self.chunk_id(),
                    "breadcrumb": breadcrumb,
                    "text": chunk_text,
                    "type": "table",
                    "token_count": count_tokens(chunk_text),
                    "page_start": page,
                    "page_end": page,
                    "tokenizer_model": get_tokenizer_model_name(),
                })
                current_rows = [row]
            else:
                current_rows.append(row)
        
        # Final chunk
        if current_rows:
            chunk_text = f"{breadcrumb}\n\n" + "\n".join(current_rows)
            chunks.append({
                "chunk_id": self.chunk_id(),
                "breadcrumb": breadcrumb,
                "text": chunk_text,
                "type": "table",
                "token_count": count_tokens(chunk_text),
                "page_start": page,
                "page_end": page,
                "tokenizer_model": get_tokenizer_model_name(),
            })
        
        return chunks


def create_hierarchical_chunks(structured_elements: List[Dict]) -> List[Dict]:
    """
    Main entry point: convert structured elements to hierarchical chunks.
    
    Applies fix.md principles:
    - One section per chunk
    - Accurate heading levels
    - Hierarchical breadcrumbs
    - Split only above 800 tokens
    """
    chunker = HierarchicalChunker()
    return chunker.chunk_elements(structured_elements)
