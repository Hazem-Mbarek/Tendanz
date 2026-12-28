"""
Pydantic schemas for LLM-assisted hierarchy resolution.

Defines request and response structures for LLM hierarchy proposals.
Completely generic - works for any document structure without hardcoding.
"""

from pydantic import BaseModel, Field, validator
from typing import List, Optional, Dict, Any
from enum import Enum


class StructuralRole(str, Enum):
    """Generic structural roles for any document."""
    HEADING = "heading"
    SUBHEADING = "subheading"
    PARAGRAPH = "paragraph"
    BULLET_POINT = "bullet_point"
    TABLE = "table"
    DEFINITION = "definition"
    CAPTION = "caption"
    FOOTER = "footer"
    UNKNOWN = "unknown"


class ResolutionStatus(str, Enum):
    """Confidence in LLM's hierarchy proposal."""
    RESOLVED = "resolved"
    AMBIGUOUS = "ambiguous"
    UNRESOLVED = "unresolved"


class ElementContextInfo(BaseModel):
    """Minimal context about an element for LLM analysis."""
    element_id: str = Field(..., description="Unique element identifier")
    text: str = Field(..., description="Element text content (truncated to 500 chars if needed)")
    docling_type: str = Field(..., description="Type from Docling (heading, paragraph, table, etc.)")
    page_number: int = Field(..., description="Page number in document")
    position_on_page: str = Field(
        default="unknown",
        description="Position hint: 'top', 'middle', 'bottom' (optional, from layout)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "element_id": "elem_15",
                "text": "Article 2 - Coverage Details",
                "docling_type": "heading",
                "page_number": 3,
                "position_on_page": "top"
            }
        }


class ContextualBatch(BaseModel):
    """Batch of related elements with context for LLM analysis."""
    batch_id: str = Field(..., description="Unique batch identifier")
    elements: List[ElementContextInfo] = Field(..., description="Elements to analyze")
    preceding_context: Optional[str] = Field(
        default=None,
        description="Text from previous resolved section for context"
    )
    following_context: Optional[str] = Field(
        default=None,
        description="Text from next resolved section for context"
    )
    document_type_hint: Optional[str] = Field(
        default=None,
        description="Inferred document type (insurance policy, contract, manual, etc.)"
    )
    ambiguity_reason: str = Field(
        default="structural_uncertainty",
        description="Why this batch is ambiguous (numbering_pattern, layout_change, mixed_content, etc.)"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "batch_id": "batch_001",
                "elements": [
                    {
                        "element_id": "elem_15",
                        "text": "2. Coverage",
                        "docling_type": "heading",
                        "page_number": 3,
                        "position_on_page": "top"
                    },
                    {
                        "element_id": "elem_16",
                        "text": "Coverage includes fire and theft.",
                        "docling_type": "paragraph",
                        "page_number": 3,
                        "position_on_page": "middle"
                    }
                ],
                "preceding_context": "TITRE I - Garanties",
                "document_type_hint": "insurance_policy",
                "ambiguity_reason": "numbering_pattern"
            }
        }


class LLMHierarchyRequest(BaseModel):
    """Request to LLM for hierarchy resolution."""
    batches: List[ContextualBatch] = Field(..., description="Batches of ambiguous elements")
    instruction: str = Field(
        default="""Analyze the structural hierarchy of these document elements.

For each element, determine:
1. Is it a heading/section, or regular content?
2. What is its hierarchical level (1=top-level title, 2=major section, 3=subsection, 4=content)?
3. Which previous element (if any) is its parent heading?
4. How confident are you (resolved/ambiguous/unresolved)?

Output JSON with these exact fields for each element.
Use generic logic - work for any document structure, any language, any format.
If uncertain, mark as 'ambiguous' rather than guessing.""",
        description="Instruction prompt for LLM"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "batches": [],
                "instruction": "..."
            }
        }


class HierarchyProposal(BaseModel):
    """LLM's proposal for a single element's hierarchy."""
    element_id: str = Field(..., description="Element identifier")
    structural_role: StructuralRole = Field(
        ...,
        description="Role: heading, paragraph, etc."
    )
    heading_level: Optional[int] = Field(
        default=None,
        description="Level 1-4 if it's a heading, null otherwise"
    )
    parent_element_id: Optional[str] = Field(
        default=None,
        description="Element ID of parent heading (or null if top-level)"
    )
    status: ResolutionStatus = Field(
        default=ResolutionStatus.AMBIGUOUS,
        description="Confidence: resolved, ambiguous, or unresolved"
    )
    reasoning: Optional[str] = Field(
        default=None,
        description="Brief explanation of why this hierarchy was chosen"
    )
    confidence_score: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence 0.0-1.0"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "element_id": "elem_15",
                "structural_role": "heading",
                "heading_level": 2,
                "parent_element_id": "elem_10",
                "status": "resolved",
                "reasoning": "Numbered like '2. ...' at top of page, clearly a section heading",
                "confidence_score": 0.95
            }
        }


class LLMHierarchyResponse(BaseModel):
    """LLM's response with hierarchy proposals."""
    proposals: List[HierarchyProposal] = Field(
        ...,
        description="Hierarchy proposal for each element"
    )
    batch_summary: str = Field(
        default="",
        description="Overall analysis summary"
    )
    ambiguous_elements: List[str] = Field(
        default_factory=list,
        description="Element IDs that remain ambiguous"
    )
    overall_confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Overall confidence in proposals"
    )
    
    @validator('proposals')
    def validate_proposals(cls, v):
        if not v:
            raise ValueError("Must have at least one proposal")
        return v
    
    class Config:
        json_schema_extra = {
            "example": {
                "proposals": [
                    {
                        "element_id": "elem_15",
                        "structural_role": "heading",
                        "heading_level": 2,
                        "parent_element_id": "elem_10",
                        "status": "resolved",
                        "reasoning": "...",
                        "confidence_score": 0.95
                    }
                ],
                "batch_summary": "Clear section structure with standard numbering",
                "ambiguous_elements": [],
                "overall_confidence": 0.90
            }
        }


class ValidationResult(BaseModel):
    """Result of validating LLM proposals."""
    is_valid: bool = Field(..., description="Whether proposals passed validation")
    errors: List[str] = Field(default_factory=list, description="Validation errors found")
    warnings: List[str] = Field(default_factory=list, description="Non-fatal warnings")
    details: Dict[str, Any] = Field(default_factory=dict, description="Validation details")
    
    class Config:
        json_schema_extra = {
            "example": {
                "is_valid": True,
                "errors": [],
                "warnings": ["Element elem_20 confidence below threshold (0.4)"],
                "details": {"checked_cycles": 0, "checked_ordering": 15}
            }
        }


class HierarchyDecision(BaseModel):
    """Final hierarchy decision for an element."""
    element_id: str = Field(..., description="Element identifier")
    heading_level: Optional[int] = Field(default=None, description="Level 1-4 if heading")
    parent_element_id: Optional[str] = Field(default=None, description="Parent heading ID")
    source: str = Field(
        ...,
        description="Where this decision came from: 'python_heuristic', 'llm_resolved', 'llm_ambiguous', or 'fallback'"
    )
    confidence: float = Field(
        default=0.5,
        ge=0.0,
        le=1.0,
        description="Confidence in this decision"
    )
    
    class Config:
        json_schema_extra = {
            "example": {
                "element_id": "elem_15",
                "heading_level": 2,
                "parent_element_id": "elem_10",
                "source": "llm_resolved",
                "confidence": 0.95
            }
        }


class HierarchyReport(BaseModel):
    """Diagnostic report about hierarchy resolution."""
    total_elements: int = Field(..., description="Total elements processed")
    python_confident: int = Field(default=0, description="Decisions from Python heuristics")
    llm_resolved: int = Field(default=0, description="Decisions from LLM (confident)")
    llm_ambiguous: int = Field(default=0, description="Decisions from LLM (uncertain)")
    fallback_used: int = Field(default=0, description="Fallback decisions")
    llm_calls: int = Field(default=0, description="Number of LLM requests made")
    llm_failures: int = Field(default=0, description="LLM calls that failed")
    total_time_seconds: float = Field(default=0.0, description="Total processing time")
    
    class Config:
        json_schema_extra = {
            "example": {
                "total_elements": 884,
                "python_confident": 750,
                "llm_resolved": 100,
                "llm_ambiguous": 20,
                "fallback_used": 14,
                "llm_calls": 7,
                "llm_failures": 0,
                "total_time_seconds": 15.3
            }
        }
