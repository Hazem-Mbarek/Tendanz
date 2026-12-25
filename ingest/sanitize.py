"""
Step 2: Sanitize (ON HOLD FOR MVP)
Planned: Scan for injection attempts and quarantine suspicious content.
Current: No-op pass-through.
"""

from typing import Dict, List, Tuple


def sanitize_parsed_doc(parsed_doc: Dict) -> Tuple[Dict, List[Dict]]:
    """
    Sanitize a parsed document.
    Currently: no-op. Returns document and empty quarantine list.
    
    Future implementation:
    - Scan for injection patterns (AI-targeted commands)
    - Remove suspicious elements
    - Save to quarantine/ for review
    """
    return parsed_doc, []


if __name__ == "__main__":
    test_doc = {
        "doc_id": "test",
        "elements": [
            {"type": "text", "text": "Normal content"},
        ]
    }
    
    result, quarantine = sanitize_parsed_doc(test_doc)
    print(f"Sanitized: {len(result['elements'])} elements")
    print(f"Quarantined: {len(quarantine)} elements")
