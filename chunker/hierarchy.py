"""Step 2: Classify headings and build hierarchical stack."""

import re
from typing import List, Dict, Tuple, Optional
from dataclasses import dataclass
import logging

logger = logging.getLogger(__name__)


@dataclass
class StackEntry:
    """Entry in the heading stack."""
    family: str          # title, article, number, letter, plain, local, exclusion
    level: int           # rank (10, 20, 30, 70, 75, 72, 80)
    numbers: Optional[List[int]] = None  # for number family: [2, 1, 3]
    text: str = ""       # heading text
    elem_id: str = ""    # element ID
    used: bool = False   # has body text under it


class HierarchyBuilder:
    """Build heading hierarchy from classified elements."""
    
    def __init__(self, config: 'Config'):
        """Initialize with config."""
        self.config = config
        self.stack: List[StackEntry] = []
        self.held_headings: List[Tuple[List[str], StackEntry]] = []  # (path, entry)
    
    def classify(self, elem: Dict) -> Optional[Tuple[str, int, Optional[List[int]]]]:
        """
        Classify a heading element.
        
        Returns:
            (family, level, numbers) or None if body text
        """
        if not elem.get('is_heading'):
            return None
        
        text = elem.get('text', '')
        section_tag = elem.get('section_tag', '')
        
        heading_cfg = self.config.get('heading', {})
        patterns = self.config.patterns
        
        # Rule 1: Check if ends with body_endings (and not exclusion tag)
        body_endings = heading_cfg.get('body_endings', [':', '.', ';'])
        if text and text[-1] in body_endings:
            if section_tag == 'exclusion':
                # Exclusion heading with ending
                return ('exclusion', 72, None)
            else:
                # Body text (lead-in)
                return None
        
        # Rule 2: Title pattern
        if m := patterns['title'].search(text):
            return ('title', 10, None)
        
        # Rule 3: Article pattern
        if m := patterns['article'].search(text):
            article_num = int(m.group(1))
            return ('article', 20, article_num)
        
        # Rule 4: Letter pattern
        if patterns['letter'].search(text):
            return ('letter', 80, None)
        
        # Rule 5: Plain text if too long (might be a heading, might be body)
        if len(text) > heading_cfg.get('max_chars', 120):
            if section_tag == 'exclusion':
                return ('exclusion', 72, None)
            else:
                return None
        
        # Rule 6: Number pattern
        if m := patterns['number'].search(text):
            num_str = m.group(1)
            numbers = [int(x) for x in num_str.split('.')]
            
            # Is it a single number?
            if len(numbers) == 1:
                n = numbers[0]
                # Check if we have opened numbers and if this is the next
                opened = [s for s in self.stack if s.family == 'number']
                singles = [s for s in opened if s.numbers and len(s.numbers) == 1]
                
                if opened and singles:
                    last_single = singles[-1]
                    if n != last_single.numbers[0] + 1:
                        # It's a list restart inside a section
                        return ('local', 75, numbers)
                elif opened:
                    # Non-sequential single under opened number
                    return ('local', 75, numbers)
                
                return ('number', 30, numbers)
            else:
                # Multi-part number: 2.1, 3.2.1, etc
                depth = len(numbers) - 1
                level = 30 + 5 * min(depth, 2)
                return ('number', level, numbers)
        
        # Rule 7: Plain unnumbered heading
        if section_tag == 'exclusion':
            return ('exclusion', 72, None)
        elif text:
            return ('plain', 70, None)
        
        return None
    
    def process_heading(self, elem: Dict) -> List[str]:
        """
        Process a heading element and return current path.
        
        Args:
            elem: Heading element from filtered list
        
        Returns:
            Current path after processing
        """
        classified = self.classify(elem)
        if not classified:
            # Not a heading
            return self._get_path()
        
        family, level, numbers = classified
        text = elem.get('text', '')
        elem_id = elem.get('elem_id', '')
        
        # Rule 1: If Article 1 and we've seen Article before, empty stack
        if family == 'article' and numbers == 1:
            seen_article = any(s.family == 'article' for s in self.stack)
            if seen_article:
                # Hold any unused headings
                for entry in self.stack:
                    if not entry.used:
                        path = self._get_path()
                        self.held_headings.append((path, entry))
                self.stack.clear()
        
        # Rule 2: Pop entries with level >= new level
        self.stack = [s for s in self.stack if s.level < level]
        
        # Rule 3: Push new heading
        entry = StackEntry(
            family=family,
            level=level,
            numbers=numbers,
            text=text,
            elem_id=elem_id,
            used=False
        )
        self.stack.append(entry)
        
        return self._get_path()
    
    def process_body(self):
        """Mark all stack entries as used (has body text)."""
        for entry in self.stack:
            entry.used = True
    
    def _get_path(self) -> List[str]:
        """Get current path from stack."""
        path = []
        for entry in self.stack:
            path.append(entry.text)
        return path
    
    def finalize(self) -> List[Dict]:
        """
        Finalize processing. Return held headings to append to last unit.
        
        Returns:
            List of held heading entries
        """
        result = []
        for path, entry in self.held_headings:
            result.append({
                'family': entry.family,
                'level': entry.level,
                'numbers': entry.numbers,
                'text': entry.text,
                'elem_id': entry.elem_id,
                'path': path
            })
        return result


def build_hierarchy(elements: List[Dict], config: 'Config') -> Tuple[List[Dict], List[str]]:
    """
    Step 2: Classify headings and build hierarchy.
    
    Args:
        elements: Filtered elements from step 1
        config: Config object
    
    Returns:
        (elements_with_paths, outline)
    """
    builder = HierarchyBuilder(config)
    result = []
    outline = []
    
    for elem in elements:
        if elem.get('is_heading'):
            path = builder.process_heading(elem)
            elem['title_path'] = path[:]
            result.append(elem)
            
            # Add to outline
            depth = len(path)
            indent = "  " * (depth - 1)
            outline.append(f"{indent}{elem.get('text', '')[:60]}")
        else:
            builder.process_body()
            elem['title_path'] = builder._get_path()
            result.append(elem)
    
    # Finalize and append held headings
    held = builder.finalize()
    for entry in held:
        logger.debug(f"Held heading: {entry['text']}")
    
    return result, outline
