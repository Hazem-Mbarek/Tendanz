"""Step 3: Build units (groupable text chunks)."""

from typing import List, Dict, Tuple
from dataclasses import dataclass, field
import logging

from chunker_tables import extract_table_text

logger = logging.getLogger(__name__)


@dataclass
class Unit:
    """A unit of text that should stay together."""
    title_path: List[str]      # Heading path
    lines: List[str]           # Text lines or table rows
    elem_ids: List[str]        # Element IDs
    pages: List[int]           # Page numbers
    exclusion: bool = False    # Is this an exclusion?
    is_lead: bool = False      # Is this a lead-in (ends with :)?
    
    def __hash__(self):
        """Hash for deduplication."""
        path_str = ' > '.join(self.title_path)
        text_str = '\n'.join(self.lines)
        return hash((path_str, text_str, self.exclusion))


def build_units(elements: List[Dict]) -> List[Unit]:
    """
    Step 3: Build units from elements.
    
    Rules:
    - exclusion = true if element or any heading in stack has section_tag == 'exclusion'
    - Table = one unit, one line per row
    - Element ending in : = lead unit, following list_items join it
    - Other elements = standalone units
    
    Args:
        elements: Elements from hierarchy step (with title_path)
    
    Returns:
        List of Unit objects
    """
    units = []
    pending_lead: Unit = None  # Current lead unit waiting for items
    
    for i, elem in enumerate(elements):
        elem_type = elem.get('type', '')
        text = elem.get('text', '')
        title_path = elem.get('title_path', [])
        elem_id = elem.get('elem_id', '')
        page = elem.get('page', 1)
        section_tag = elem.get('section_tag', '')
        
        # Determine if exclusion
        is_exclusion = section_tag == 'exclusion'
        
        # Handle tables
        if elem_type == 'table':
            # Save any pending lead
            if pending_lead:
                units.append(pending_lead)
                pending_lead = None
            
            # Format table
            table_text = extract_table_text(elem)
            table_lines = table_text.split('\n')
            
            unit = Unit(
                title_path=title_path,
                lines=table_lines,
                elem_ids=[elem_id],
                pages=[page],
                exclusion=is_exclusion,
                is_lead=False
            )
            units.append(unit)
        
        # Handle lead-in (text ending in : or . or ;)
        elif text and text[-1] in ':.;':
            # Save any previous lead
            if pending_lead:
                units.append(pending_lead)
            
            pending_lead = Unit(
                title_path=title_path,
                lines=[text],
                elem_ids=[elem_id],
                pages=[page],
                exclusion=is_exclusion,
                is_lead=True
            )
        
        # Handle list items
        elif elem_type == 'list_item':
            if pending_lead and pending_lead.title_path == title_path and pending_lead.exclusion == is_exclusion:
                # Append to pending lead
                pending_lead.lines.append(text)
                pending_lead.elem_ids.append(elem_id)
                pending_lead.pages.append(page)
            else:
                # Save pending lead and start new unit
                if pending_lead:
                    units.append(pending_lead)
                pending_lead = None
                
                unit = Unit(
                    title_path=title_path,
                    lines=[text],
                    elem_ids=[elem_id],
                    pages=[page],
                    exclusion=is_exclusion,
                    is_lead=False
                )
                units.append(unit)
        
        # Handle other elements
        else:
            # Save pending lead
            if pending_lead:
                units.append(pending_lead)
                pending_lead = None
            
            if text:  # Only create unit if has text
                unit = Unit(
                    title_path=title_path,
                    lines=[text],
                    elem_ids=[elem_id],
                    pages=[page],
                    exclusion=is_exclusion,
                    is_lead=False
                )
                units.append(unit)
    
    # Save final pending lead
    if pending_lead:
        units.append(pending_lead)
    
    return units
