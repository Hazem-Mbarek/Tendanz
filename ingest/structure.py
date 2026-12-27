"""
Step 2: Build Hierarchy
Infers heading levels from parser output.
Produces breadcrumbs and section tags.
"""

import re
import logging
from typing import List, Dict, Any, Optional, Tuple

logger = logging.getLogger(__name__)


class StructureBuilder:
    """Infer document structure from elements."""
    
    def __init__(self):
        self.headings_stack = []  # Stack of (level, text, element_id)
        self.current_id = 0
    
    def next_id(self) -> str:
        """Generate unique element ID."""
        self.current_id += 1
        return f"elem_{self.current_id}"
    
    def infer_heading_level(self, text: str, elem_type: str, prev_elem: Optional[Dict]) -> int:
        """
        Infer heading level from text patterns.
        Returns 1-4 (1=Titre, 2=Chapitre, 3=Article, 4=subsection)
        """
        text = text.strip()
        
        # Level 1: Document title patterns
        if re.match(r"^(TITRE|TITRE\s+I+|CHAPITRE\s+I+)", text, re.IGNORECASE):
            return 1
        
        # Level 2: Roman numerals (Titre II, Chapter I)
        if re.match(r"^(TITRE|CHAPITRE)\s+[IVX]+", text, re.IGNORECASE):
            return 2
        
        # Level 3: Article or numbered section (Article 1, N. 1, 1.)
        if re.match(r"^(Article|Art\.|ARTICLE|ART\.)\s+\d+", text, re.IGNORECASE):
            return 3
        if re.match(r"^(N\.|n\.)\s+\d+", text, re.IGNORECASE):
            return 3
        if re.match(r"^\d+\.\s+", text):
            return 3
        
        # Level 4: Subsections or unnumbered under articles
        # Could be "1.1", "a)", "i)", or just continuation
        if re.match(r"^\d+\.\d+", text):  # e.g., "1.1"
            return 4
        if re.match(r"^[a-z]\)", text, re.IGNORECASE):  # e.g., "a)"
            return 4
        if re.match(r"^[ivxlc]+\)", text, re.IGNORECASE):  # e.g., "i)"
            return 4
        
        # Default based on element type
        if elem_type == "heading" or elem_type == "title" or elem_type == "section_header":
            return 2  # Default heading to level 2
        
        return 4  # Paragraph is level 4 (content)
    
    def tag_section(self, text: str, elem_type: str) -> Optional[str]:
        """
        Tag section type: definition, exclusion, common_exclusion, or text.
        """
        lower_text = text.lower()
        
        # Glossaire, Définitions, Lexique
        if any(x in lower_text for x in ["glossaire", "définition", "lexique", "terms", "terminology"]):
            return "definition"
        
        # Exclusions générales (common exclusions)
        if "exclusion" in lower_text and "générale" in lower_text:
            return "common_exclusion"
        
        # Exclusions
        if "exclusion" in lower_text or "sont exclus" in lower_text.lower():
            return "exclusion"
        
        return "text"
    
    def build_breadcrumb(self, stack: List[Tuple[int, str, str]]) -> str:
        """
        Build breadcrumb from heading stack.
        Example: "MRH > Dégâts des eaux > Franchise"
        """
        # Sort stack by level and extract text
        sorted_stack = sorted(stack, key=lambda x: x[0])
        breadcrumb_parts = [text for level, text, elem_id in sorted_stack]
        return " > ".join(breadcrumb_parts)
    
    def structure_elements(self, elements: List[Dict]) -> Tuple[List[Dict], List[Dict]]:
        """
        Structure elements by inferring hierarchy and adding breadcrumbs.
        Returns (structured_elements, parents_for_expansion)
        """
        structured = []
        parents = []  # Full sections for retrieval expansion
        heading_stack = []  # (level, text, elem_id)
        current_parent_id = None
        
        for i, elem in enumerate(elements):
            text = elem.get("text", "")
            elem_type = elem.get("type", "")
            page_num = elem.get("page", 0)
            
            elem_id = self.next_id()
            
            # Infer heading level
            level = self.infer_heading_level(text, elem_type, elements[i-1] if i > 0 else None)
            
            # Update heading stack based on level
            # Remove items from stack that are >= current level
            heading_stack = [(lv, txt, eid) for lv, txt, eid in heading_stack if lv < level]
            
            # Add current element to stack if it's a heading
            if level <= 3:
                heading_stack.append((level, text[:50], elem_id))  # Truncate for breadcrumb
                current_parent_id = elem_id
            
            # Build breadcrumb
            breadcrumb = self.build_breadcrumb(heading_stack)
            if not breadcrumb:
                breadcrumb = "Document"
            
            # Tag section
            section_tag = self.tag_section(text, elem_type)
            
            # Structured element
            structured_elem = elem.copy()
            structured_elem.update({
                "elem_id": elem_id,
                "level": level,
                "breadcrumb": breadcrumb,
                "section_tag": section_tag,
                "parent_id": current_parent_id,
            })
            structured.append(structured_elem)
            
            # Save parent sections for expansion
            if level <= 2 and len(text) > 50:
                parent_elem = {
                    "parent_id": elem_id,
                    "breadcrumb": breadcrumb,
                    "text": text,
                    "section_tag": section_tag,
                    "page": page_num,
                }
                parents.append(parent_elem)
        
        return structured, parents


def structure_parsed_doc(
    parsed_doc: Dict,
    skip_if_structured: bool = True,
) -> Tuple[Dict, List[Dict]]:
    """
    Add structure to parsed document.
    Returns (structured_doc, parents_list)
    """
    builder = StructureBuilder()
    structured, parents = builder.structure_elements(parsed_doc.get("elements", []))
    
    result = parsed_doc.copy()
    result["elements"] = structured
    
    return result, parents


if __name__ == "__main__":
    # Test
    test_elements = [
        {"type": "title", "text": "TITRE I - Garanties", "page": 1},
        {"type": "heading", "text": "Article 1 - Garantie principale", "page": 1},
        {"type": "paragraph", "text": "La garantie principale couvre...", "page": 1},
        {"type": "heading", "text": "Article 2 - Exclusions", "page": 2},
        {"type": "paragraph", "text": "Sont exclus: ...", "page": 2},
    ]
    
    test_doc = {
        "doc_id": "test",
        "source_file": "test.pdf",
        "product": "MRH",
        "total_pages": 2,
        "elements": test_elements,
    }
    
    structured, parents, diag = structure_parsed_doc(test_doc)
    for elem in structured["elements"]:
        print(f"L{elem['level']} | {elem['breadcrumb'][:40]} | {elem['text'][:40]}")
