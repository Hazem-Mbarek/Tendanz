"""
LLM-assisted hierarchy resolver.

Detects ambiguous structural elements and uses LLM to resolve them.
Works on any PDF without hardcoding.
"""

import re
import logging
from typing import List, Dict, Tuple, Optional, Set
from dataclasses import dataclass
from hierarchy_schema import (
    ElementContextInfo,
    ContextualBatch,
    HierarchyProposal,
    HierarchyDecision,
    ResolutionStatus,
    StructuralRole,
    HierarchyReport,
)

logger = logging.getLogger(__name__)


@dataclass
class ConfidenceScore:
    """Confidence assessment for a hierarchy decision."""
    is_heading: float  # 0.0-1.0: certainty it's a heading
    level: float  # 0.0-1.0: certainty of heading level
    parent: float  # 0.0-1.0: certainty of parent relationship
    overall: float  # 0.0-1.0: overall confidence


class HierarchyResolver:
    """Resolves ambiguous hierarchy decisions using LLM."""

    def __init__(
        self,
        confidence_threshold: float = 0.7,
        ambiguity_threshold: float = 0.6,
        batch_size: int = 15,
        require_llm: bool = False,
    ):
        """
        Args:
            confidence_threshold: Score >= this uses Python decision without LLM
            ambiguity_threshold: Score < this triggers LLM analysis
            batch_size: Max elements per LLM request
            require_llm: If True, all ambiguous elements sent to LLM
        """
        self.confidence_threshold = confidence_threshold
        self.ambiguity_threshold = ambiguity_threshold
        self.batch_size = batch_size
        self.require_llm = require_llm
        self.report = HierarchyReport(total_elements=0)

    def assess_confidence(
        self,
        element: Dict,
        previous_element: Optional[Dict] = None,
        heuristic_level: Optional[int] = None,
    ) -> ConfidenceScore:
        """
        Assess confidence in existing heuristic hierarchy decision.
        Uses generic patterns that work on ANY document.
        """
        text = element.get("text", "").strip()
        elem_type = element.get("type", "")

        # --- IS_HEADING Assessment ---
        is_heading_score = 0.0

        # Strong indicators it's a heading
        if elem_type in ["heading", "title", "section_header"]:
            is_heading_score += 0.3
        if heuristic_level and heuristic_level <= 3:
            is_heading_score += 0.3

        # Text pattern indicators
        # Roman numerals (TITRE I, CHAPITRE II)
        if re.match(r"^[A-Z\s]+(I{1,3}|IV|V|IX|X+|L+|C+)$", text):
            is_heading_score += 0.3
        # Standard numbering (1., 2., 1.1, 1.2.3)
        elif re.match(r"^\d+(\.\d+)?(\.\d+)?\s*[-:]?\s*", text):
            is_heading_score += 0.2  # Could be heading or numbered paragraph
        # ALL CAPS short text (likely term definition)
        elif text.isupper() and len(text) < 100 and len(text) > 3:
            is_heading_score += 0.15  # Medium confidence
        # Known heading keywords (generic, language-agnostic)
        heading_keywords = [
            "chapter", "chapitre", "section", "article", "title", "titre",
            "clause", "part", "partie", "annex", "annexe", "appendix",
            "definitions", "définitions", "glossary", "glossaire",
            "contents", "table", "index", "preface", "préambule",
        ]
        lower_text = text.lower()
        if any(kw in lower_text for kw in heading_keywords):
            is_heading_score += 0.25

        # Text length (long single-line text likely not a heading)
        if len(text) > 200:
            is_heading_score -= 0.2

        is_heading_score = min(1.0, max(0.0, is_heading_score))

        # --- LEVEL Assessment (if heading) ---
        level_score = 0.5  # Default: uncertain
        if is_heading_score > 0.5 and heuristic_level:
            # Strong if matched clear pattern
            if heuristic_level == 1 and re.match(
                r"^(TITRE|CHAPITRE|CHAPTER|PART)\s+[IVX]+", text, re.IGNORECASE
            ):
                level_score = 0.95
            # Clear article numbering
            elif heuristic_level == 2 and re.match(
                r"^(Article|Art\.)\s+\d+", text, re.IGNORECASE
            ):
                level_score = 0.90
            # Numbered sections
            elif heuristic_level in [2, 3] and re.match(r"^\d+(\.\d+)?\s", text):
                level_score = 0.75
            # Ambiguous numbering
            elif heuristic_level == 3 and re.match(r"^\d+\.", text):
                level_score = 0.5  # Could be level 2 or 3
            # Unknown heading
            else:
                level_score = 0.4

        # --- PARENT Assessment ---
        parent_score = 0.5  # Default: uncertain
        if heuristic_level and heuristic_level <= 2:
            parent_score = 0.7  # Likely clear parent exists
        elif heuristic_level == 3:
            parent_score = 0.5  # Might be under level 2 or independent

        # --- OVERALL ---
        overall = (is_heading_score + level_score + parent_score) / 3

        return ConfidenceScore(
            is_heading=is_heading_score,
            level=level_score,
            parent=parent_score,
            overall=overall,
        )

    def identify_ambiguous_regions(
        self, elements: List[Dict]
    ) -> Tuple[List[int], List[int]]:
        """
        Identify which element indices are ambiguous (need LLM help).
        Returns (confident_indices, ambiguous_indices).
        """
        confident = []
        ambiguous = []

        for i, elem in enumerate(elements):
            if not elem.get("text", "").strip():
                # Empty elements: low confidence
                ambiguous.append(i)
                continue

            heuristic_level = elem.get("level")
            confidence = self.assess_confidence(elem, elements[i - 1] if i > 0 else None, heuristic_level)

            if confidence.overall >= self.confidence_threshold:
                confident.append(i)
            elif confidence.overall < self.ambiguity_threshold:
                ambiguous.append(i)
            else:
                # Medium confidence: depends on require_llm flag
                if self.require_llm:
                    ambiguous.append(i)
                else:
                    confident.append(i)

        return confident, ambiguous

    def create_batches(
        self, elements: List[Dict], ambiguous_indices: List[int]
    ) -> List[ContextualBatch]:
        """
        Create batches of ambiguous elements with context.
        Groups nearby ambiguous elements and includes surrounding context.
        """
        if not ambiguous_indices:
            return []

        batches = []
        batch_num = 0

        # Group ambiguous indices into continuous regions
        regions = []
        current_region = [ambiguous_indices[0]]

        for idx in ambiguous_indices[1:]:
            # If within batch_size distance, group together
            if idx - current_region[-1] <= self.batch_size:
                current_region.append(idx)
            else:
                regions.append(current_region)
                current_region = [idx]
        regions.append(current_region)

        # Create batches for each region
        for region in regions:
            batch_num += 1
            batch_elements = []

            # Add ambiguous elements
            for idx in region:
                elem = elements[idx]
                batch_elements.append(
                    ElementContextInfo(
                        element_id=elem.get("elem_id", f"elem_{idx}"),
                        text=elem.get("text", "")[:500],  # Truncate for LLM
                        docling_type=elem.get("type", "paragraph"),
                        page_number=elem.get("page", 0),
                        position_on_page=self._estimate_position(elem, elements),
                    )
                )

            # Add context from previous resolved element
            preceding_context = None
            if region[0] > 0:
                prev_idx = region[0] - 1
                if prev_idx not in ambiguous_indices:
                    prev_elem = elements[prev_idx]
                    preceding_context = f"{prev_elem.get('breadcrumb', '')} > {prev_elem.get('text', '')[:100]}"

            # Add context from next resolved element
            following_context = None
            last_region_idx = region[-1]
            if last_region_idx < len(elements) - 1:
                next_idx = last_region_idx + 1
                if next_idx not in ambiguous_indices:
                    next_elem = elements[next_idx]
                    following_context = f"{next_elem.get('text', '')[:100]}"

            # Infer document type from content
            doc_type_hint = self._infer_document_type(elements)

            # Determine ambiguity reason
            ambiguity_reason = self._determine_ambiguity_reason(elements, region)

            batch = ContextualBatch(
                batch_id=f"batch_{batch_num:03d}",
                elements=batch_elements,
                preceding_context=preceding_context,
                following_context=following_context,
                document_type_hint=doc_type_hint,
                ambiguity_reason=ambiguity_reason,
            )
            batches.append(batch)

        return batches

    def validate_proposals(
        self,
        proposals: List[HierarchyProposal],
        all_elements: List[Dict],
        ambiguous_indices: List[int],
    ) -> Tuple[bool, List[str], List[str]]:
        """
        Validate LLM proposals against constraints.
        Returns (is_valid, errors, warnings).
        """
        errors = []
        warnings = []
        element_ids = {elem.get("elem_id", f"elem_{i}"): i for i, elem in enumerate(all_elements)}

        # Track parent relationships to detect cycles
        parent_map = {}

        for proposal in proposals:
            elem_id = proposal.element_id

            # --- Check 1: Element ID exists ---
            if elem_id not in element_ids:
                errors.append(f"Element ID '{elem_id}' not found in document")
                continue

            elem_idx = element_ids[elem_id]

            # --- Check 2: Heading level valid ---
            if proposal.heading_level is not None:
                if not (1 <= proposal.heading_level <= 4):
                    errors.append(f"Element '{elem_id}': heading_level {proposal.heading_level} out of range 1-4")

            # --- Check 3: Parent exists ---
            if proposal.parent_element_id:
                if proposal.parent_element_id not in element_ids:
                    errors.append(
                        f"Element '{elem_id}': parent '{proposal.parent_element_id}' not found"
                    )
                else:
                    parent_idx = element_ids[proposal.parent_element_id]

                    # --- Check 4: Parent before child (document order) ---
                    if parent_idx >= elem_idx:
                        errors.append(
                            f"Element '{elem_id}': parent appears after child (order violation)"
                        )

                    # --- Check 5: Track for cycle detection ---
                    parent_map[elem_id] = proposal.parent_element_id

            # --- Check 6: Confidence threshold ---
            if proposal.confidence_score < 0.5:
                warnings.append(
                    f"Element '{elem_id}': confidence very low ({proposal.confidence_score})"
                )

            # --- Check 7: Status consistency ---
            if proposal.status == ResolutionStatus.RESOLVED and proposal.confidence_score < 0.6:
                warnings.append(
                    f"Element '{elem_id}': marked 'resolved' but confidence {proposal.confidence_score} < 0.6"
                )

        # --- Check 8: Detect cycles in parent relationships ---
        for elem_id, parent_id in parent_map.items():
            visited = set()
            current = parent_id
            while current and current not in visited:
                visited.add(current)
                current = parent_map.get(current)
            if current and current in visited:
                errors.append(f"Cycle detected: {elem_id} -> ... -> {current}")

        is_valid = len(errors) == 0

        return is_valid, errors, warnings
    
    def apply_decisions(
        self,
        elements: List[Dict],
        decisions: List[HierarchyDecision],
    ) -> List[Dict]:
        """
        Apply hierarchy decisions back to elements.
        Updates level and parent_id for each element.
        """
        decision_map = {d.element_id: d for d in decisions}
        
        for elem in elements:
            elem_id = elem.get("elem_id", f"elem_{elements.index(elem)}")
            
            if elem_id in decision_map:
                decision = decision_map[elem_id]
                elem["level"] = decision.heading_level or 4  # Default to 4 if null
                elem["parent_id"] = decision.parent_element_id
                elem["hierarchy_source"] = decision.source  # Diagnostic
        
        return elements

    def merge_hierarchies(
        self,
        elements: List[Dict],
        heuristic_decisions: List[Dict],
        llm_proposals: Optional[List[HierarchyProposal]],
        ambiguous_indices: List[int],
    ) -> Tuple[List[HierarchyDecision], HierarchyReport]:
        """
        Merge heuristic decisions with LLM proposals.
        Heuristics are baseline; LLM enhances ambiguous regions.
        Returns final hierarchy decisions and diagnostics report.
        """
        decisions: List[HierarchyDecision] = []
        llm_map = {p.element_id: p for p in (llm_proposals or [])}
        ambiguous_set = set(ambiguous_indices)

        for i, elem in enumerate(elements):
            elem_id = elem.get("elem_id", f"elem_{i}")

            # Decision priority:
            # 1. If element was NOT ambiguous, use heuristic (high confidence)
            # 2. If element was ambiguous:
            #    a. If LLM resolved it with high confidence, use LLM
            #    b. Otherwise, use heuristic as fallback

            if i not in ambiguous_set:
                # Use heuristic: high confidence
                decision = HierarchyDecision(
                    element_id=elem_id,
                    heading_level=elem.get("level"),
                    parent_element_id=elem.get("parent_id"),
                    source="python_heuristic",
                    confidence=0.9,  # Heuristic was confident
                )
                self.report.python_confident += 1
            else:
                # Element was ambiguous
                if elem_id in llm_map:
                    proposal = llm_map[elem_id]

                    if proposal.status == ResolutionStatus.RESOLVED:
                        # LLM resolved it
                        decision = HierarchyDecision(
                            element_id=elem_id,
                            heading_level=proposal.heading_level,
                            parent_element_id=proposal.parent_element_id,
                            source="llm_resolved",
                            confidence=proposal.confidence_score,
                        )
                        self.report.llm_resolved += 1
                    else:
                        # LLM left it ambiguous, use heuristic fallback
                        decision = HierarchyDecision(
                            element_id=elem_id,
                            heading_level=elem.get("level"),
                            parent_element_id=elem.get("parent_id"),
                            source="llm_ambiguous",
                            confidence=proposal.confidence_score,
                        )
                        self.report.llm_ambiguous += 1
                else:
                    # LLM didn't return proposal (error?), use heuristic fallback
                    decision = HierarchyDecision(
                        element_id=elem_id,
                        heading_level=elem.get("level"),
                        parent_element_id=elem.get("parent_id"),
                        source="fallback",
                        confidence=0.5,
                    )
                    self.report.fallback_used += 1

            decisions.append(decision)

        return decisions, self.report

    # ===== HELPER METHODS =====

    def _estimate_position(self, element: Dict, all_elements: List[Dict]) -> str:
        """Estimate element's position on page (top/middle/bottom)."""
        # Simple heuristic: index position among elements on same page
        page = element.get("page", 0)
        same_page = [e for e in all_elements if e.get("page") == page]
        if not same_page:
            return "unknown"

        idx_on_page = same_page.index(element)
        total_on_page = len(same_page)

        if idx_on_page <= total_on_page * 0.3:
            return "top"
        elif idx_on_page >= total_on_page * 0.7:
            return "bottom"
        else:
            return "middle"

    def _infer_document_type(self, elements: List[Dict]) -> str:
        """Infer document type from content (generic, works on any doc)."""
        # Look for keywords in first 50 elements
        text_sample = " ".join([e.get("text", "") for e in elements[:50]]).lower()

        document_types = {
            "insurance_policy": ["insurance", "assurance", "coverage", "claim", "policy", "garantie", "couverture"],
            "contract": ["contract", "contrat", "agree", "accord", "terms", "terms and conditions"],
            "legal_document": ["court", "legal", "statute", "law", "regulation"],
            "manual": ["instructions", "user guide", "chapter", "section", "how to"],
            "report": ["report", "analysis", "findings", "conclusion", "recommendation"],
        }

        for doc_type, keywords in document_types.items():
            if any(kw in text_sample for kw in keywords):
                return doc_type

        return "generic_document"

    def _determine_ambiguity_reason(self, elements: List[Dict], region: List[int]) -> str:
        """Determine why elements in region are ambiguous."""
        if not region:
            return "unknown"

        region_text = " ".join([elements[i].get("text", "") for i in region])

        if any(re.match(r"^\d+(\.\d+)+", elements[i].get("text", "")) for i in region):
            return "complex_numbering"
        elif any(elements[i].get("type") == "table" for i in region):
            return "mixed_content_with_tables"
        elif len(region_text) > 500:
            return "large_text_region"
        else:
            return "structural_uncertainty"


if __name__ == "__main__":
    # Test confidence scoring
    resolver = HierarchyResolver()

    test_elem = {
        "text": "Article 2 - Coverage Details",
        "type": "heading",
        "level": 2,
    }

    confidence = resolver.assess_confidence(test_elem, heuristic_level=2)
    print(f"Confidence for 'Article 2 - Coverage Details': {confidence.overall:.2f}")
    print(f"  - Is heading: {confidence.is_heading:.2f}")
    print(f"  - Level: {confidence.level:.2f}")
    print(f"  - Parent: {confidence.parent:.2f}")
