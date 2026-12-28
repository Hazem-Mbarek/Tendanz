"""
Step 2: Build Hierarchy
Simple stack-based heading detection with config-driven vocabulary.
Integrates table of contents parsing for authoritative chapter list.

RANK rules:
- top-level keyword + number: 1
- section keyword + N (bare N under ARTICLE is list item): 2
- bare N (from TOC or series): 2
- N.M: 3, plus one for each further part
- unnumbered or lettered: last numbered rank + 1
- unnumbered before any numbered heading: 99

TOC handling:
- If TOC exists, use its chapter list as authoritative
- Add missing chapters to breadcrumb as "from_toc"
- If no TOC, use bare number series rule
"""

import re
import logging
from typing import List, Dict, Any, Optional, Tuple, Set
from heading_config import (
    TOP_LEVEL_KEYWORDS,
    SECTION_KEYWORDS,
    TOC_KEYWORDS,
    EXCLUSION_PATTERNS,
    DEFINITION_PATTERNS,
    MAX_DEPTH,
    POSTCODE_PATTERN,
    PHONE_PATTERN,
    CURRENCY_PATTERN,
    ADDRESS_LINE_PATTERNS,
)

logger = logging.getLogger(__name__)


class TableOfContents:
    """Parse and manage table of contents."""
    
    def __init__(self, elements: List[Dict]):
        self.entries = []  # (number_sequence, text, indent_level)
        self.has_toc = False
        self._parse(elements)
    
    def _parse(self, elements: List[Dict]) -> None:
        """Parse TOC from elements. Look for TOC section and extract entries."""
        # Look for document_index type or TOC keyword
        toc_start = None
        
        for idx, elem in enumerate(elements):
            # Method 1: Look for document_index type (Docling marks TOC as this)
            if elem.get('type') == 'document_index':
                toc_start = idx
                # For document_index, extract entries from the index metadata
                self._parse_from_document_index(elem, elements, idx)
                return
            
            # Method 2: Look for TOC keyword in text
            text = elem.get('text', '').strip().lower()
            if any(keyword in text for keyword in TOC_KEYWORDS):
                toc_start = idx
                break
        
        if toc_start is None:
            return
        
        # Collect entries until next major section
        self.has_toc = True
        toc_found_any = False
        
        for idx in range(toc_start + 1, min(toc_start + 150, len(elements))):
            elem = elements[idx]
            text = elem.get('text', '').strip()
            elem_type = elem.get('type', '')
            
            if not text:
                continue
            
            # Stop at next major section only if we already found TOC entries
            if toc_found_any and elem_type in ['heading', 'title', 'section_header']:
                if len(text) > 20 and not re.match(r'^\d+', text):
                    break
            
            # Extract number and text
            entry = self._parse_entry(text)
            if entry:
                self.entries.append(entry)
                toc_found_any = True
    
    def _parse_from_document_index(self, elem: Dict, elements: List[Dict], idx: int) -> None:
        """Extract entries from document_index element."""
        # Docling's document_index has index_entries field
        index_entries = elem.get('index_entries', [])
        self.has_toc = len(index_entries) > 0
        
        for entry_data in index_entries:
            # entry_data has: level, text, page, [page_offset]
            level = entry_data.get('level', 0)
            text = entry_data.get('text', '').strip()
            
            if text:
                # Try to extract number sequence from text
                match = re.match(r'^(\d+(?:\.\d+)*)\s*[-.)]*\s+(.+)', text)
                if match:
                    number_seq = match.group(1)
                    entry_text = match.group(2).strip()
                else:
                    # No number, use full text
                    number_seq = None
                    entry_text = text
                
                if number_seq:
                    self.entries.append((number_seq, entry_text, level))
    
    def _parse_entry(self, text: str) -> Optional[Tuple[str, str, int]]:
        """
        Parse TOC entry.
        Returns (number_sequence, clean_text, indent_level) or None.
        
        Entries like: "1. Title", "1.1 Subtitle", "   2. Next"
        """
        # Count leading spaces for indent level
        indent = len(text) - len(text.lstrip())
        indent_level = indent // 2  # Assuming 2 spaces per level
        
        clean = text.strip()
        
        # Extract number sequence (1, 1.1, 2.3.4, etc.)
        match = re.match(r'^(\d+(?:\.\d+)*)\s*[-.)]*\s+(.+)', clean)
        if match:
            number_seq = match.group(1)
            entry_text = match.group(2).strip()
            # Remove page numbers often at end (not stored, as doc says don't rely on them)
            entry_text = re.sub(r'\s+\d+\s*$', '', entry_text).strip()
            return (number_seq, entry_text, indent_level)
        
        return None
    
    def get_chapter_numbers(self) -> Set[str]:
        """Get set of all chapter numbers from TOC."""
        return {num for num, _, _ in self.entries if num.count('.') == 0}
    
    def get_subdot_numbers(self, chapter: str) -> Set[str]:
        """Get all N.1, N.2, etc. for a chapter."""
        prefix = f"{chapter}."
        return {num for num, _, _ in self.entries if num.startswith(prefix)}
    
    def print_toc(self) -> None:
        """Print parsed TOC."""
        if not self.has_toc or not self.entries:
            return
        
        print(f"\n--- Table of Contents ({len(self.entries)} entries) ---")
        for number, text, indent in self.entries:
            indent_str = "  " * indent
            print(f"{indent_str}{number} {text[:50]}")


class BareNumberAnalyzer:
    """Analyze bare number candidates and find the longest increasing series."""
    
    def __init__(self, elements: List[Dict], toc: TableOfContents):
        self.elements = elements
        self.toc = toc
        self.candidates = []
        self.chapter_numbers = set()
        
        if not toc.has_toc:
            self._analyze_without_toc()
    
    def _analyze_without_toc(self):
        """Find chapters from bare number series (when no TOC)."""
        # Collect all bare number candidates
        for idx, elem in enumerate(self.elements):
            text = elem.get('text', '').strip()
            if not text:
                continue
            
            num = self._extract_bare_number(text)
            if num is not None:
                page = elem.get('page', 0)
                self.candidates.append((num, idx, page))
        
        if self.candidates:
            self._find_longest_series()
    
    def _extract_bare_number(self, text: str) -> Optional[int]:
        """Extract single bare number N from text."""
        text = text.strip()
        # Match "N." or "N -" or "N-" (space optional after separator)
        match = re.match(r'^(\d+)\s*[-.]', text)
        if match:
            num_str = match.group(1)
            if not self._is_skip_pattern(num_str):
                return int(num_str)
        return None
    
    def _is_skip_pattern(self, text: str) -> bool:
        """Check if text is address/phone/amount."""
        for pattern in [POSTCODE_PATTERN, PHONE_PATTERN, CURRENCY_PATTERN]:
            if re.match(pattern, text):
                return True
        return False
    
    def _find_longest_series(self):
        """Find the increasing series that spans most pages, allowing gaps 1-2."""
        if not self.candidates:
            return
        
        best_series = []
        best_span = 0
        
        for start_idx in range(len(self.candidates)):
            num, _, start_page = self.candidates[start_idx]
            series = [(num, start_idx, start_page)]
            last_num = num
            
            for check_idx in range(start_idx + 1, len(self.candidates)):
                check_num, _, check_page = self.candidates[check_idx]
                gap = check_num - last_num
                
                if gap > 0 and gap <= 2:
                    series.append((check_num, check_idx, check_page))
                    last_num = check_num
                elif gap > 2:
                    break
            
            if len(series) >= 2:
                span = series[-1][2] - series[0][2]
                if span > best_span or (span == best_span and len(series) > len(best_series)):
                    best_span = span
                    best_series = series
        
        if best_series:
            self.chapter_numbers = {num for num, _, _ in best_series}
    
    def is_chapter(self, number: int) -> bool:
        """Check if number is a chapter."""
        if self.toc.has_toc:
            return str(number) in self.toc.get_chapter_numbers()
        return number in self.chapter_numbers


class HeadingDetector:
    """Detect headings using configured vocabulary."""
    
    @staticmethod
    def remove_leading_marker(text: str) -> str:
        """Remove leading > and similar decorative markers."""
        return re.sub(r'^[>•\-*]+\s*', '', text.strip())
    
    @staticmethod
    def remove_doubled_text(text: str) -> str:
        """Remove doubled text."""
        words = text.split()
        if len(words) >= 2 and words[0].lower() == words[-1].lower():
            return ' '.join(words[:-1])
        return text
    
    @staticmethod
    def is_skip_pattern(text: str) -> bool:
        """Check if text is address/phone/postcode/amount."""
        text = text.strip()
        for pattern in [POSTCODE_PATTERN, PHONE_PATTERN, CURRENCY_PATTERN] + ADDRESS_LINE_PATTERNS:
            if re.match(pattern, text, re.IGNORECASE):
                return True
        return False
    
    @staticmethod
    def extract_number_sequence(text: str) -> Optional[str]:
        """Extract number sequence like '2.1' or '22.10'."""
        match = re.match(r'^(\d+(?:\.\d+)*)\s*[-.)]*\s+', text.strip())
        if match:
            return match.group(1)
        return None
    
    @staticmethod
    def extract_keyword_match(text: str, keywords: List[str]) -> Optional[Tuple[str, Optional[int]]]:
        """Check if text starts with keyword + optional number."""
        text_lower = text.lower()
        for keyword in keywords:
            pattern = rf'^{re.escape(keyword)}\s+(\d+)?'
            match = re.match(pattern, text_lower)
            if match:
                number = int(match.group(1)) if match.group(1) else None
                return (keyword, number)
        return None
    
    @staticmethod
    def is_heading(text: str, elem_type: str) -> bool:
        """Determine if text should be treated as heading."""
        text = text.strip()
        
        if len(text) < 2:
            return False
        
        if HeadingDetector.is_skip_pattern(text):
            return False
        
        if elem_type == 'section_header':
            return True
        
        if elem_type not in ['text', 'paragraph', 'list_item']:
            if elem_type in ['heading', 'title']:
                return True
            return False
        
        # Check for keyword patterns
        if HeadingDetector.extract_keyword_match(text, TOP_LEVEL_KEYWORDS):
            return True
        if HeadingDetector.extract_keyword_match(text, SECTION_KEYWORDS):
            return True
        
        # Check for bare number
        num_seq = HeadingDetector.extract_number_sequence(text)
        if num_seq and not HeadingDetector.is_skip_pattern(num_seq):
            return True
        
        return False


class HeadingRanker:
    """Calculate heading rank based on content."""
    
    def __init__(self, bare_analyzer: BareNumberAnalyzer):
        self.bare_analyzer = bare_analyzer
        self.last_numbered_rank = None
        self.current_section_keyword = None  # Current ARTICLE context
    
    def set_section_context(self, keyword: Optional[str]):
        """Set if we're inside a section keyword (ARTICLE)."""
        self.current_section_keyword = keyword
    
    def calculate_rank(self, text: str, is_heading: bool) -> int:
        """Calculate rank."""
        if not is_heading:
            return 99
        
        text = text.strip()
        
        # Top-level keywords
        match = HeadingDetector.extract_keyword_match(text, TOP_LEVEL_KEYWORDS)
        if match:
            self.last_numbered_rank = 1
            return 1
        
        # Section keywords
        match = HeadingDetector.extract_keyword_match(text, SECTION_KEYWORDS)
        if match:
            keyword, number = match
            self.set_section_context(keyword)
            if number:
                self.last_numbered_rank = 2
                return 2
        
        # Bare numbers
        num_seq = HeadingDetector.extract_number_sequence(text)
        if num_seq and not HeadingDetector.is_skip_pattern(num_seq):
            dot_count = num_seq.count('.')
            if dot_count == 0:
                # Single number "N."
                number = int(num_seq)
                # If under ARTICLE, it's a list item (rank 3+)
                if self.current_section_keyword:
                    return self.last_numbered_rank + 1 if self.last_numbered_rank else 3
                # Otherwise, check if it's a chapter
                if self.bare_analyzer.is_chapter(number):
                    self.last_numbered_rank = 2
                    return 2
                # Not a chapter, treat as unnumbered
                return self.last_numbered_rank + 1 if self.last_numbered_rank else 99
            else:
                # Dotted number N.M
                rank = 2 + dot_count
                self.last_numbered_rank = rank
                return rank
        
        # Unnumbered
        if self.last_numbered_rank is not None:
            return self.last_numbered_rank + 1
        else:
            return 99


class HeadingStack:
    """Manage stack of open headings."""
    
    def __init__(self):
        self.stack: List[Tuple[int, str, str, bool]] = []  # (rank, text, elem_id, from_toc)
    
    def push(self, rank: int, text: str, elem_id: str, from_toc: bool = False) -> None:
        """Remove all items with rank >= current, then add."""
        self.stack = [(r, t, eid, ft) for r, t, eid, ft in self.stack if r < rank]
        self.stack.append((rank, text, elem_id, from_toc))
    
    def get_breadcrumb(self) -> str:
        """Return breadcrumb from current stack."""
        if not self.stack:
            return "Document"
        texts = [text for rank, text, eid, _ in self.stack]
        return " > ".join(texts)
    
    def get_breadcrumb_with_markers(self) -> str:
        """Return breadcrumb with [from_toc] markers."""
        if not self.stack:
            return "Document"
        parts = []
        for rank, text, eid, from_toc in self.stack:
            if from_toc:
                parts.append(f"{text} [from_toc]")
            else:
                parts.append(text)
        return " > ".join(parts)
    
    def get_parent_id(self) -> Optional[str]:
        """Get parent heading ID."""
        if not self.stack:
            return None
        return self.stack[-1][2]
    
    def get_level(self) -> int:
        """Current depth = stack size."""
        return len(self.stack)


class StructureBuilder:
    """Build document structure with TOC integration."""
    
    def __init__(self):
        self.stack = HeadingStack()
        self.ranker = None
        self.bare_analyzer = None
        self.toc = None
        self.current_id = 0
        self.chapters = []
    
    def next_id(self) -> str:
        """Generate unique element ID."""
        self.current_id += 1
        return f"elem_{self.current_id}"
    
    def tag_by_breadcrumb(self, breadcrumb: str) -> str:
        """Tag based on breadcrumb patterns."""
        breadcrumb_lower = breadcrumb.lower()
        
        for pattern in EXCLUSION_PATTERNS:
            if re.search(pattern, breadcrumb_lower, re.IGNORECASE):
                return 'exclusion'
        
        for pattern in DEFINITION_PATTERNS:
            if re.search(pattern, breadcrumb_lower, re.IGNORECASE):
                return 'definition'
        
        return 'text'
    
    def structure_elements(self, elements: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """Structure elements."""
        # Initialize
        self.toc = TableOfContents(elements)
        self.bare_analyzer = BareNumberAnalyzer(elements, self.toc)
        self.ranker = HeadingRanker(self.bare_analyzer)
        
        # Check for section keywords
        has_section_keyword = any(
            HeadingDetector.extract_keyword_match(elem.get('text', ''), SECTION_KEYWORDS)
            for elem in elements
        )
        
        structured = []
        parents = []
        self.stack = HeadingStack()
        self.chapters = []
        
        for elem in elements:
            text = elem.get("text", "").strip()
            elem_type = elem.get("type", "")
            page_num = elem.get("page", 0)
            
            elem_id = self.next_id()
            
            is_heading = HeadingDetector.is_heading(text, elem_type)
            
            if is_heading and text:
                clean_text = HeadingDetector.remove_leading_marker(text)
                clean_text = HeadingDetector.remove_doubled_text(clean_text)
                
                rank = self.ranker.calculate_rank(clean_text, is_heading=True)
                
                if self.stack.get_level() >= MAX_DEPTH:
                    rank = MAX_DEPTH
                
                self.stack.push(rank, clean_text, elem_id)
                
                if rank == 2:
                    self.chapters.append((clean_text, page_num))
                
                breadcrumb = self.stack.get_breadcrumb()
                parent_id = self.stack.get_parent_id()
                if parent_id == elem_id:
                    parent_id = None
                
                section_tag = self.tag_by_breadcrumb(breadcrumb)
                
                elem_copy = elem.copy()
                elem_copy.update({
                    "elem_id": elem_id,
                    "is_heading": True,
                    "level": self.stack.get_level(),
                    "rank": rank,
                    "breadcrumb": breadcrumb,
                    "parent_id": parent_id,
                    "section_tag": section_tag,
                    "text": clean_text,
                })
                structured.append(elem_copy)
                
                if rank <= 2 and len(clean_text) > 10:
                    parent_elem = {
                        "parent_id": elem_id,
                        "breadcrumb": breadcrumb,
                        "text": clean_text,
                        "section_tag": section_tag,
                        "page": page_num,
                    }
                    parents.append(parent_elem)
            
            else:
                breadcrumb = self.stack.get_breadcrumb()
                parent_id = self.stack.get_parent_id()
                section_tag = self.tag_by_breadcrumb(breadcrumb)
                
                elem_copy = elem.copy()
                elem_copy.update({
                    "elem_id": elem_id,
                    "is_heading": False,
                    "level": self.stack.get_level() + 1,
                    "rank": 99,
                    "breadcrumb": breadcrumb,
                    "parent_id": parent_id,
                    "section_tag": section_tag,
                })
                structured.append(elem_copy)
        
        return structured, parents


def structure_parsed_doc(parsed_doc: Dict) -> Tuple[Dict, List[Dict]]:
    """Add structure to parsed document."""
    builder = StructureBuilder()
    structured, parents = builder.structure_elements(parsed_doc.get("elements", []))
    
    # Convert TOC to serializable dict
    toc_dict = {
        "has_toc": builder.toc.has_toc,
        "entries": [
            {"number": num, "text": text, "indent": indent}
            for num, text, indent in builder.toc.entries
        ]
    } if builder.toc else {}
    
    result = parsed_doc.copy()
    result["elements"] = structured
    result["_toc"] = toc_dict
    result["_chapters"] = builder.chapters
    
    return result, parents


def print_heading_tree(structured_doc: Dict, pdf_name: str = "Document") -> None:
    """Print heading tree and TOC comparison."""
    print(f"\n{'='*80}")
    print(f"DOCUMENT: {pdf_name}")
    print(f"{'='*80}")
    
    toc_dict = structured_doc.get("_toc", {})
    if toc_dict and toc_dict.get("has_toc"):
        print(f"\n--- Table of Contents ({len(toc_dict.get('entries', []))} entries) ---")
        for entry in toc_dict.get("entries", [])[:20]:
            indent_str = "  " * entry.get("indent", 0)
            num = entry.get("number", "")
            text = entry.get("text", "")[:50]
            print(f"{indent_str}{num} {text}")
        if len(toc_dict.get("entries", [])) > 20:
            print(f"  ... and {len(toc_dict.get('entries', [])) - 20} more")
    
    chapters = structured_doc.get("_chapters", [])
    if chapters:
        print(f"\n--- Detected Chapters ({len(chapters)}) ---")
        for text, page in chapters[:20]:
            print(f"  p.{page}: {text[:50]}")
        if len(chapters) > 20:
            print(f"  ... and {len(chapters) - 20} more")
    
    print(f"\n--- Heading Tree ---")
    elements = structured_doc.get("elements", [])
    headings = [e for e in elements if e.get("is_heading")]
    
    for heading in headings[:50]:
        level = heading.get("level", 0)
        text = heading.get("text", "")[:50]
        rank = heading.get("rank", 99)
        indent = "  " * (level - 1)
        print(f"{indent}[L{level} R{rank}] {text}")
    
    if len(headings) > 50:
        print(f"  ... and {len(headings) - 50} more headings")
    
    print(f"\n--- Verification ---")
    total_elements = len(elements)
    total_headings = len(headings)
    max_depth = max((e.get("level", 0) for e in elements), default=0)
    
    print(f"Total elements: {total_elements}")
    print(f"Total headings: {total_headings}")
    print(f"Max depth: {max_depth} / {MAX_DEPTH}")
    
    print(f"\n{'='*80}\n")

