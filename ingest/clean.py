"""
Step 3: Clean normalized text
Removes control characters, normalizes Unicode, decodes HTML entities,
removes leaders and image placeholders, drops TOC and headers/footers.
"""

import re
import unicodedata
from html import unescape
from typing import Dict, Optional


def normalize_unicode(text: str) -> str:
    """Normalize to NFC form."""
    return unicodedata.normalize("NFC", text)


def decode_html_entities(text: str) -> str:
    """Decode HTML entities like &nbsp; &mdash; etc."""
    return unescape(text)


def remove_control_characters(text: str) -> str:
    """Remove control characters except newlines and tabs."""
    return "".join(ch for ch in text if unicodedata.category(ch)[0] != "C" or ch in "\n\t")


def remove_stray_escapes(text: str) -> str:
    """Remove stray backslash escapes like \\n that aren't real newlines."""
    # Remove \\ followed by letters/digits (escaped text)
    text = re.sub(r"\\\\([a-zA-Z0-9])", r"\1", text)
    return text


def remove_dot_leaders(text: str) -> str:
    """Remove dot leaders (.....) used in tables of contents."""
    # Match sequences of 3+ dots with optional spaces
    text = re.sub(r"\s*\.{3,}\s*", " ", text)
    return text


def remove_image_placeholders(text: str) -> str:
    """Remove image placeholders like [Image] [IMG] etc."""
    text = re.sub(r"\[(Image|IMG|image|Figure|FIGURE|Fig)\]", "", text)
    text = re.sub(r"\{(Image|IMG|image|Figure|FIGURE|Fig)\}", "", text)
    return text


def is_toc_or_header_footer(text: str, page_num: int, element_type: str) -> bool:
    """
    Heuristic to detect table of contents or page headers/footers.
    Returns True if should be dropped.
    """
    # TOC indicators
    toc_patterns = [
        r"(?i)table\s+of\s+contents",
        r"(?i)table\s+des\s+matières",
        r"(?i)sommaire",
        r"(?i)index",
    ]
    
    # Header/footer patterns (page numbers, repeated text at top/bottom)
    header_footer_patterns = [
        r"^Page\s+\d+",
        r"^\d+\s+Page",
        r"^©.*(?:All rights|Tous droits)",
        r"^-+\s*$",  # Just dashes
    ]
    
    lower_text = text.lower().strip()
    
    # Check TOC
    for pattern in toc_patterns:
        if re.search(pattern, lower_text):
            return True
    
    # Check header/footer (simple heuristic)
    if element_type in ["heading", "paragraph"] and len(lower_text) < 50:
        for pattern in header_footer_patterns:
            if re.search(pattern, lower_text):
                return True
    
    return False


def clean_element(element: Dict) -> Optional[Dict]:
    """
    Clean a single element.
    Returns cleaned element, or None if should be dropped.
    """
    text = element.get("text", "")
    elem_type = element.get("type", "")
    page_num = element.get("page", 0)
    
    # Apply cleaning pipeline
    text = normalize_unicode(text)
    text = decode_html_entities(text)
    text = remove_control_characters(text)
    text = remove_stray_escapes(text)
    text = remove_dot_leaders(text)
    text = remove_image_placeholders(text)
    
    # Strip whitespace
    text = text.strip()
    
    # Drop empty elements
    if not text:
        return None
    
    # Drop TOC and header/footer
    if is_toc_or_header_footer(text, page_num, elem_type):
        return None
    
    # Return cleaned element
    cleaned = element.copy()
    cleaned["text"] = text
    return cleaned


def clean_parsed_doc(parsed_doc: Dict) -> Dict:
    """
    Clean all elements in a parsed document.
    Returns new document with cleaned elements.
    """
    cleaned_elements = []
    for elem in parsed_doc.get("elements", []):
        cleaned = clean_element(elem)
        if cleaned is not None:
            cleaned_elements.append(cleaned)
    
    result = parsed_doc.copy()
    result["elements"] = cleaned_elements
    return result


if __name__ == "__main__":
    # Test
    import json
    
    test_elem = {
        "type": "paragraph",
        "text": "This&nbsp;is&nbsp;a&nbsp;test&nbsp;with&#160;entities.",
        "page": 1,
    }
    
    cleaned = clean_element(test_elem)
    print("Original:", test_elem["text"])
    print("Cleaned:", cleaned["text"] if cleaned else "DROPPED")
