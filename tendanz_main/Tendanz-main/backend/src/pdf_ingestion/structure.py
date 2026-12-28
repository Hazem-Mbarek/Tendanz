"""
Structure Detection Module
Detects headings, sections, and document structure.
"""

from typing import Dict, Any, List
import re


class StructureDetector:
    """Detects document structure (headings, sections, hierarchy)."""
    
    # French heading patterns
    HEADING_PATTERNS = {
        "article": r"^(?:article|art\.)\s+(\d+(?:[a-z])?)(?:\s*[-–]\s*|\.?\s+)(.*?)$",
        "chapter": r"^(?:chapitre|chap\.)\s+(\d+|[IVX]+)(?:\s*[-–]\s*|\.?\s+)(.*?)$",
        "section": r"^(?:section|§)\s+(\d+(?:[a-z])?)(?:\s*[-–]\s*|\.?\s+)(.*?)$",
        "title": r"^(?:titre|titre\s+[IVX]+)(?:\s*[-–]\s*|\.?\s+)(.*?)$",
        "clause": r"^(?:clause|cond\.?)\s+(\d+(?:[a-z])?)(?:\s*[-–]\s*|\.?\s+)(.*?)$"
    }
    
    def __init__(self, text: str):
        self.text = text
        self.lines = text.split('\n')
        self.warnings: List[str] = []
    
    def detect_structure(self) -> Dict[str, Any]:
        """
        Detect document structure from text.
        Returns headings and sections.
        """
        headings = []
        sections = []
        
        for line_num, line in enumerate(self.lines):
            line_stripped = line.strip()
            
            # Skip empty lines and very short lines
            if not line_stripped or len(line_stripped) < 3:
                continue
            
            # Detect markdown headings
            heading_match = re.match(r'^(#{1,6})\s+(.+?)$', line_stripped)
            if heading_match:
                level = len(heading_match.group(1))
                text = heading_match.group(2)
                headings.append({
                    "type": "heading",
                    "level": level,
                    "text": text,
                    "line_number": line_num,
                    "source": "markdown"
                })
                continue
            
            # Detect numbered patterns (French)
            heading_type = self._detect_heading_pattern(line_stripped)
            if heading_type:
                match_data = heading_type
                headings.append({
                    "type": "heading",
                    "level": self._get_heading_level(match_data),
                    "text": line_stripped,
                    "line_number": line_num,
                    "source": "pattern",
                    "pattern_type": match_data.get("pattern_type")
                })
        
        # Build sections from headings
        sections = self._build_sections(headings)
        
        return {
            "headings": headings,
            "sections": sections,
            "heading_count": len(headings),
            "section_count": len(sections),
            "warnings": self.warnings
        }
    
    def _detect_heading_pattern(self, line: str) -> Dict[str, Any]:
        """
        Detect if line matches known heading patterns.
        Returns match info or None.
        """
        for pattern_type, pattern in self.HEADING_PATTERNS.items():
            match = re.match(pattern, line, re.IGNORECASE)
            if match:
                return {
                    "pattern_type": pattern_type,
                    "groups": match.groups(),
                    "match": match
                }
        return None
    
    def _get_heading_level(self, match_data: Dict[str, Any]) -> int:
        """Determine heading level based on pattern type."""
        pattern_type = match_data.get("pattern_type", "")
        
        # Map pattern types to heading levels
        level_map = {
            "title": 1,
            "chapter": 2,
            "section": 3,
            "article": 4,
            "clause": 5
        }
        
        return level_map.get(pattern_type, 6)
    
    def _build_sections(self, headings: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
        """Build hierarchical sections from detected headings."""
        sections = []
        current_section = None
        
        for heading in headings:
            level = heading.get("level", 6)
            
            # Create new section for level 1-2 headings
            if level <= 2:
                if current_section:
                    sections.append(current_section)
                
                current_section = {
                    "title": heading.get("text", ""),
                    "level": level,
                    "start_line": heading.get("line_number", 0),
                    "subsections": []
                }
            
            # Add subsections
            elif current_section and level > 2:
                current_section["subsections"].append({
                    "title": heading.get("text", ""),
                    "level": level,
                    "start_line": heading.get("line_number", 0)
                })
        
        # Add last section
        if current_section:
            sections.append(current_section)
        
        return sections
    
    def extract_sections_as_blocks(self) -> List[Dict[str, Any]]:
        """
        Extract document structure as text blocks.
        Returns blocks with type, content, and hierarchy info.
        """
        blocks = []
        current_heading = None
        current_content = []
        
        for line_num, line in enumerate(self.lines):
            line_stripped = line.strip()
            
            # Detect markdown heading
            heading_match = re.match(r'^(#{1,6})\s+(.+?)$', line_stripped)
            
            if heading_match:
                # Save previous block
                if current_heading:
                    blocks.append({
                        "type": "section",
                        "title": current_heading["text"],
                        "level": current_heading["level"],
                        "content": '\n'.join(current_content),
                        "line_start": current_heading["line_number"],
                        "line_end": line_num
                    })
                
                # Start new heading
                level = len(heading_match.group(1))
                current_heading = {
                    "text": heading_match.group(2),
                    "level": level,
                    "line_number": line_num
                }
                current_content = []
            
            elif current_heading and line_stripped:
                current_content.append(line)
            
            # Detect pattern-based heading
            elif not heading_match:
                heading_data = self._detect_heading_pattern(line_stripped)
                if heading_data and line_stripped:
                    if current_heading:
                        blocks.append({
                            "type": "section",
                            "title": current_heading["text"],
                            "level": current_heading["level"],
                            "content": '\n'.join(current_content),
                            "line_start": current_heading["line_number"],
                            "line_end": line_num
                        })
                    
                    current_heading = {
                        "text": line_stripped,
                        "level": self._get_heading_level(heading_data),
                        "line_number": line_num
                    }
                    current_content = []
        
        # Add final block
        if current_heading:
            blocks.append({
                "type": "section",
                "title": current_heading["text"],
                "level": current_heading["level"],
                "content": '\n'.join(current_content),
                "line_start": current_heading["line_number"],
                "line_end": len(self.lines)
            })
        
        return blocks


def detect_structure(text: str) -> Dict[str, Any]:
    """
    Main function to detect document structure.
    Returns structure information.
    """
    detector = StructureDetector(text)
    structure = detector.detect_structure()
    
    # Also extract as blocks
    blocks = detector.extract_sections_as_blocks()
    
    return {
        "success": len(detector.warnings) == 0,
        "headings": structure["headings"],
        "sections": structure["sections"],
        "blocks": blocks,
        "heading_count": structure["heading_count"],
        "section_count": structure["section_count"],
        "warnings": detector.warnings
    }
