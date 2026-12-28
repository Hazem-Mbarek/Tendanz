"""
Multi-Column PDF Layout Fixer

Reconstructs correct reading order for multi-column PDFs by:
1. Analyzing layout regions (single-col, multi-col, tables, full-width)
2. Detecting persistent column gaps
3. Reordering text within regions to match reading order
4. Repairing split words at column boundaries

Preserves:
- Raw text unchanged
- Table structure
- Full-width regions (headings)
- Original page boundaries
"""

import pymupdf
from typing import List, Dict, Tuple, Any
from dataclasses import dataclass, asdict
from enum import Enum
from pathlib import Path


class RegionType(Enum):
    """Types of text regions in a document"""
    SINGLE_COLUMN = "single_column"      # Normal text flow
    MULTI_COLUMN = "multi_column"        # Multiple columns detected
    TABLE = "table"                      # Tabular data (preserve structure)
    FULL_WIDTH = "full_width"            # Headings, section breaks
    UNKNOWN = "unknown"


@dataclass
class TextBlock:
    """A single text element with position info"""
    text: str
    x0: float          # Left edge
    y0: float          # Top edge
    x1: float          # Right edge
    y1: float          # Bottom edge
    page: int
    block_id: int
    
    @property
    def x_center(self) -> float:
        """Center X coordinate"""
        return (self.x0 + self.x1) / 2
    
    @property
    def y_center(self) -> float:
        """Center Y coordinate"""
        return (self.y0 + self.y1) / 2
    
    @property
    def width(self) -> float:
        """Block width"""
        return self.x1 - self.x0
    
    @property
    def height(self) -> float:
        """Block height"""
        return self.y1 - self.y0


@dataclass
class Region:
    """A contiguous region of text (single/multi-column, table, etc)"""
    region_type: RegionType
    blocks: List[TextBlock]
    x_min: float
    x_max: float
    y_min: float
    y_max: float
    columns: List[List[TextBlock]] = None  # For multi-column: blocks grouped by column
    
    @property
    def width(self) -> float:
        return self.x_max - self.x_min
    
    @property
    def height(self) -> float:
        return self.y_max - self.y_min


class ColumnDetector:
    """Detects column layout in PDF pages"""
    
    MIN_COLUMN_GAP = 30  # Minimum gap in points to consider a column boundary
    MIN_GAP_PERSISTENCE = 0.5  # Minimum % of lines where gap must appear
    
    def __init__(self):
        self.changes = []
    
    def extract_blocks(self, pdf_path: str, page_num: int = 0) -> List[TextBlock]:
        """Extract text blocks with bounding boxes from PDF page"""
        doc = pymupdf.open(str(pdf_path))
        page = doc[page_num]
        
        blocks = []
        text_dict = page.get_text('dict')
        
        for block_idx, block in enumerate(text_dict['blocks']):
            if 'lines' not in block:
                continue
            
            for line in block['lines']:
                for span in line['spans']:
                    if 'text' not in span or not span['text'].strip():
                        continue
                    
                    bbox = span['bbox']
                    blocks.append(TextBlock(
                        text=span['text'],
                        x0=bbox[0],
                        y0=bbox[1],
                        x1=bbox[2],
                        y1=bbox[3],
                        page=page_num,
                        block_id=len(blocks)
                    ))
        
        doc.close()
        return blocks
    
    def detect_column_gaps(self, blocks: List[TextBlock]) -> List[float]:
        """
        Detect persistent column gaps by analyzing X-coordinates.
        
        Returns list of X-positions where columns are separated.
        """
        if len(blocks) < 5:
            return []
        
        # Collect left and right edges of blocks, sorted
        left_edges = sorted(set([round(b.x0, -1) for b in blocks]))
        right_edges = sorted(set([round(b.x1, -1) for b in blocks]))
        
        # Find gaps between consecutive right edges and left edges
        # This indicates unused space between columns
        gaps = []
        
        for i in range(len(right_edges) - 1):
            right = right_edges[i]
            # Find next left edge
            next_lefts = [l for l in left_edges if l > right + 20]
            if next_lefts:
                next_left = next_lefts[0]
                gap_size = next_left - right
                
                if gap_size > self.MIN_COLUMN_GAP:
                    gaps.append((right, next_left, gap_size))
        
        # Find the largest gap (most likely to be column separator)
        if gaps:
            gaps.sort(key=lambda x: x[2], reverse=True)
            main_gap = gaps[0]
            gap_x_min, gap_x_max, gap_size = main_gap
            
            # Verify: blocks should exist on both sides
            blocks_on_left = sum(1 for b in blocks if b.x1 < gap_x_min)
            blocks_on_right = sum(1 for b in blocks if b.x0 > gap_x_max)
            
            total_blocks = len(blocks)
            left_ratio = blocks_on_left / total_blocks if total_blocks > 0 else 0
            right_ratio = blocks_on_right / total_blocks if total_blocks > 0 else 0
            
            # Both sides need significant content
            if left_ratio > 0.1 and right_ratio > 0.1:
                return [gap_x_min, gap_x_max]
        
        return []
    
    def classify_region(self, blocks: List[TextBlock], page_width: float) -> RegionType:
        """Classify a region of text into its type"""
        if len(blocks) < 3:
            return RegionType.UNKNOWN
        
        # Check for full-width region (heading, section break)
        full_width_count = sum(1 for b in blocks if b.width > page_width * 0.8)
        if full_width_count > len(blocks) * 0.5:
            return RegionType.FULL_WIDTH
        
        # Check for table (multiple columns with aligned cells)
        # Simple heuristic: if blocks are aligned vertically, it's a table
        x_positions = [round(b.x0, -1) for b in blocks]
        unique_x = len(set(x_positions))
        if unique_x > len(blocks) * 0.3:  # Many unique X positions = table-like
            return RegionType.TABLE
        
        # Check for multi-column (persistent gap in X-coordinates)
        gaps = self.detect_column_gaps(blocks)
        if gaps:
            return RegionType.MULTI_COLUMN
        
        return RegionType.SINGLE_COLUMN
    
    def group_into_regions(self, blocks: List[TextBlock], page_width: float) -> List[Region]:
        """Group blocks into logical regions"""
        if not blocks:
            return []
        
        regions = []
        current_region = []
        current_y_start = blocks[0].y0
        
        for block in sorted(blocks, key=lambda b: (b.y0, b.x0)):
            # Check if this block is far from current region (new region)
            if current_region and block.y0 - current_y_start > 50:  # Large Y gap
                # Finalize current region
                region = self._create_region(current_region, page_width)
                if region:
                    regions.append(region)
                current_region = []
                current_y_start = block.y0
            
            current_region.append(block)
        
        # Finalize last region
        if current_region:
            region = self._create_region(current_region, page_width)
            if region:
                regions.append(region)
        
        return regions
    
    def _create_region(self, blocks: List[TextBlock], page_width: float) -> Region:
        """Create a region from a group of blocks"""
        if not blocks:
            return None
        
        x_min = min(b.x0 for b in blocks)
        x_max = max(b.x1 for b in blocks)
        y_min = min(b.y0 for b in blocks)
        y_max = max(b.y1 for b in blocks)
        
        region_type = self.classify_region(blocks, page_width)
        
        region = Region(
            region_type=region_type,
            blocks=blocks,
            x_min=x_min,
            x_max=x_max,
            y_min=y_min,
            y_max=y_max
        )
        
        # For multi-column regions, group blocks into columns
        if region_type == RegionType.MULTI_COLUMN:
            gaps = self.detect_column_gaps(blocks)
            if gaps:
                gap_x_min, gap_x_max = gaps
                left_col = [b for b in blocks if b.x1 < gap_x_min + 20]  # Tolerance
                right_col = [b for b in blocks if b.x0 > gap_x_max - 20]  # Tolerance
                middle_col = [b for b in blocks if gap_x_min - 20 <= b.x0 and b.x1 <= gap_x_max + 20]
                
                # Assign blocks not clearly in left/right to nearest column
                unassigned = [b for b in blocks if b not in left_col and b not in right_col]
                for b in unassigned:
                    if b.x_center < (gap_x_min + gap_x_max) / 2:
                        left_col.append(b)
                    else:
                        right_col.append(b)
                
                cols = []
                if left_col:
                    cols.append(left_col)
                if right_col:
                    cols.append(right_col)
                if cols:
                    region.columns = cols
        
        return region
    
    def repair_split_words(self, text: str, blocks: List[TextBlock]) -> Tuple[str, List[str]]:
        """
        Repair words that were split at column boundaries.
        """
        repairs_made = []
        
        # Group blocks by Y position
        y_groups = {}
        for block in blocks:
            y_key = round(block.y0, -1)
            if y_key not in y_groups:
                y_groups[y_key] = []
            y_groups[y_key].append(block)
        
        # Check adjacent blocks for split words
        for y_key, group in y_groups.items():
            sorted_group = sorted(group, key=lambda b: b.x0)
            
            for i in range(len(sorted_group) - 1):
                current = sorted_group[i]
                next_block = sorted_group[i + 1]
                
                x_gap = next_block.x0 - current.x1
                if x_gap > 50:  # Too far apart
                    continue
                
                # If next starts with lowercase, likely split word
                if next_block.text and next_block.text[0].islower() and len(current.text) > 2:
                    old = current.text + ' ' + next_block.text
                    new = current.text + next_block.text
                    
                    if old in text:
                        text = text.replace(old, new)
                        repairs_made.append(f"Repaired: {old} → {new}")
        
        return text, repairs_made
    
    def reconstruct_region_text(self, region: Region) -> str:
        """Reconstruct text for a region, respecting its type and layout"""
        if region.region_type == RegionType.SINGLE_COLUMN:
            # Sort by Y position (top to bottom), then X (left to right)
            sorted_blocks = sorted(region.blocks, key=lambda b: (b.y0, b.x0))
            return ' '.join(b.text for b in sorted_blocks)
        
        elif region.region_type == RegionType.MULTI_COLUMN and region.columns:
            # Group by Y-position within each column
            # This keeps related content (like a guarantee and its exclusions) together
            reconstructed = []
            
            for col_idx, column in enumerate(region.columns):
                if not column:
                    continue
                
                # Sort column by Y-position to maintain top-to-bottom flow
                sorted_col = sorted(column, key=lambda b: (b.y0, b.x0))
                
                # Group blocks that are on the same horizontal line (Y-proximity)
                lines = []
                current_line = []
                current_y = None
                y_tolerance = 5  # Blocks within 5pt vertically are on same line
                
                for block in sorted_col:
                    if current_y is None:
                        current_y = block.y0
                        current_line = [block]
                    elif abs(block.y0 - current_y) <= y_tolerance:
                        # Same line
                        current_line.append(block)
                    else:
                        # New line
                        if current_line:
                            # Sort line by X position (left to right)
                            current_line.sort(key=lambda b: b.x0)
                            lines.append(current_line)
                        current_line = [block]
                        current_y = block.y0
                
                # Add last line
                if current_line:
                    current_line.sort(key=lambda b: b.x0)
                    lines.append(current_line)
                
                # Join lines into column text
                col_text = '\n'.join(
                    ' '.join(b.text for b in line)
                    for line in lines
                )
                
                reconstructed.append(col_text)
            
            # Concatenate columns: left column first, then right column
            # This preserves the guarantee-to-exclusion flow in left column,
            # then continues with right column
            return '\n\n'.join(reconstructed)
        
        elif region.region_type == RegionType.TABLE:
            # For tables, preserve structure by sorting carefully
            # Group by Y position first (rows), then X position (columns)
            sorted_blocks = sorted(region.blocks, key=lambda b: (b.y0, b.x0))
            
            lines = []
            current_line = []
            current_y = None
            y_tolerance = 2  # Stricter tolerance for tables
            
            for block in sorted_blocks:
                if current_y is None:
                    current_y = block.y0
                    current_line = [block]
                elif abs(block.y0 - current_y) <= y_tolerance:
                    current_line.append(block)
                else:
                    if current_line:
                        lines.append(current_line)
                    current_line = [block]
                    current_y = block.y0
            
            if current_line:
                lines.append(current_line)
            
            return '\n'.join(' | '.join(b.text for b in line) for line in lines)
        
        elif region.region_type == RegionType.FULL_WIDTH:
            # Full-width regions: sort by Y position (top to bottom)
            sorted_blocks = sorted(region.blocks, key=lambda b: (b.y0, b.x0))
            return ' '.join(b.text for b in sorted_blocks)
        
        else:
            # Unknown: preserve order
            return ' '.join(b.text for b in region.blocks)
    
    def fix_pdf(self, pdf_path: str, page_num: int = 0) -> Dict[str, Any]:
        """
        Main entry point: Fix multi-column layout in PDF page
        
        Returns:
        {
            'success': bool,
            'raw_text': Original extracted text,
            'reconstructed_text': Fixed text with correct reading order,
            'regions': List of detected regions,
            'changes': List of changes made,
            'warnings': List of issues encountered
        }
        """
        try:
            # Extract blocks
            blocks = self.extract_blocks(pdf_path, page_num)
            
            if not blocks:
                return {
                    'success': False,
                    'raw_text': '',
                    'reconstructed_text': '',
                    'regions': [],
                    'changes': [],
                    'warnings': ['No text blocks found on page']
                }
            
            # Get page width for reference
            doc = pymupdf.open(str(pdf_path))
            page = doc[page_num]
            page_width = page.rect.width
            doc.close()
            
            # Raw text (original order)
            raw_text = ' '.join(b.text for b in sorted(blocks, key=lambda b: (b.y0, b.x0)))
            
            # Analyze layout
            regions = self.group_into_regions(blocks, page_width)
            
            # Reconstruct text respecting regions
            reconstructed_parts = []
            for region in regions:
                text = self.reconstruct_region_text(region)
                reconstructed_parts.append(text)
            
            reconstructed_text = '\n\n'.join(reconstructed_parts)
            
            # Repair split words
            reconstructed_text, repairs = self.repair_split_words(reconstructed_text, blocks)
            
            # Log changes
            changes = repairs  # Start with split-word repairs
            multi_col_regions = sum(1 for r in regions if r.region_type == RegionType.MULTI_COLUMN)
            if multi_col_regions > 0:
                changes.append(f"Detected {multi_col_regions} multi-column region(s) and reordered")
            
            return {
                'success': True,
                'raw_text': raw_text,
                'reconstructed_text': reconstructed_text,
                'regions': [
                    {
                        'type': r.region_type.value,
                        'blocks': len(r.blocks),
                        'bounds': [r.x_min, r.y_min, r.x_max, r.y_max]
                    }
                    for r in regions
                ],
                'changes': changes,
                'warnings': []
            }
        
        except Exception as e:
            return {
                'success': False,
                'raw_text': '',
                'reconstructed_text': '',
                'regions': [],
                'changes': [],
                'warnings': [f'Error processing PDF: {str(e)}']
            }


def fix_pdf_columns(pdf_path: str, page_num: int = 0) -> Dict[str, Any]:
    """
    Convenience function to fix multi-column layout in a PDF
    
    Args:
        pdf_path: Path to PDF file
        page_num: Page number to process (0-indexed)
    
    Returns:
        Dictionary with raw_text, reconstructed_text, regions, changes, warnings
    """
    detector = ColumnDetector()
    return detector.fix_pdf(pdf_path, page_num)


if __name__ == '__main__':
    # Test
    test_pdf = r'C:\Users\kills\Downloads\MVP-main\MVP-main\data\knowledge\files\CG4MRH.pdf'
    
    print("Testing column_fixer on CG4MRH.pdf")
    print("=" * 70)
    
    # Test first 3 pages (multi-column)
    for page_num in range(3):
        result = fix_pdf_columns(test_pdf, page_num)
        
        print(f"\nPage {page_num}:")
        print(f"  Success: {result['success']}")
        print(f"  Regions detected: {len(result['regions'])}")
        
        for i, region in enumerate(result['regions']):
            print(f"    Region {i}: {region['type']} ({region['blocks']} blocks)")
        
        if result['changes']:
            print(f"  Changes: {', '.join(result['changes'])}")
        
        if result['warnings']:
            print(f"  Warnings: {', '.join(result['warnings'])}")
        
        print(f"  Raw text length: {len(result['raw_text'])}")
        print(f"  Reconstructed length: {len(result['reconstructed_text'])}")
        
        # Show first 300 chars of reconstructed text
        print(f"\n  First 300 chars of reconstructed text:")
        print(f"  {result['reconstructed_text'][:300]}")
        print()
    
    # Test page 4 (single-column - should be unchanged)
    print("\n" + "=" * 70)
    print("Page 4 (single-column - should be unchanged):")
    result = fix_pdf_columns(test_pdf, 4)
    print(f"  Regions: {[r['type'] for r in result['regions']]}")
