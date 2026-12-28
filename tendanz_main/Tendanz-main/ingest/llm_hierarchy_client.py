"""
LLM client for hierarchy resolution.

Communicates with NVIDIA Nemotron endpoint to resolve ambiguous hierarchies.
Handles request/response formatting, error handling, and response parsing.
"""

import json
import logging
import time
from typing import List, Optional
import requests

from hierarchy_schema import (
    LLMHierarchyRequest,
    LLMHierarchyResponse,
    HierarchyProposal,
    ContextualBatch,
    ResolutionStatus,
    StructuralRole,
)

logger = logging.getLogger(__name__)


class LLMHierarchyClient:
    """Client for LLM-assisted hierarchy resolution."""

    def __init__(
        self,
        api_base_url: str,
        api_key: str,
        model: str = "nvidia/nemotron-4-340b-instruct",
        timeout: int = 120,
        max_retries: int = 2,
    ):
        """
        Args:
            api_base_url: Base URL for LLM endpoint (e.g., https://integrate.api.nvidia.com/v1)
            api_key: API key for authentication
            model: Model name
            timeout: Request timeout in seconds
            max_retries: Max retry attempts on failure
        """
        self.api_base_url = api_base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_retries = max_retries
        self.session = requests.Session()
        self.session.headers.update({
            "Authorization": f"Bearer {api_key}",
            "Content-Type": "application/json",
        })

    def resolve_batches(
        self, batches: List[ContextualBatch]
    ) -> tuple[List[HierarchyProposal], List[str]]:
        """
        Resolve hierarchy for batches of ambiguous elements.
        
        Args:
            batches: List of element batches to analyze
        
        Returns:
            (proposals, errors)
            proposals: List of HierarchyProposal for all elements
            errors: List of error messages encountered
        """
        all_proposals = []
        errors = []

        for batch in batches:
            logger.info(f"[LLM] Resolving batch {batch.batch_id} ({len(batch.elements)} elements)")

            try:
                proposals = self._resolve_batch(batch)
                all_proposals.extend(proposals)
                logger.info(f"[LLM] Batch {batch.batch_id} resolved: {len(proposals)} proposals")
            except Exception as e:
                error_msg = f"Batch {batch.batch_id} failed: {str(e)}"
                logger.error(f"[LLM] {error_msg}")
                errors.append(error_msg)

                # Create fallback proposals for this batch (all marked ambiguous)
                fallback_proposals = [
                    HierarchyProposal(
                        element_id=elem.element_id,
                        structural_role=StructuralRole.UNKNOWN,
                        heading_level=None,
                        parent_element_id=None,
                        status=ResolutionStatus.UNRESOLVED,
                        reasoning="LLM request failed, using fallback",
                        confidence_score=0.0,
                    )
                    for elem in batch.elements
                ]
                all_proposals.extend(fallback_proposals)

        return all_proposals, errors

    def _resolve_batch(self, batch: ContextualBatch) -> List[HierarchyProposal]:
        """
        Send a single batch to LLM and parse response.
        """
        # Build request
        request = LLMHierarchyRequest(batches=[batch])

        # Build prompt
        prompt = self._build_prompt(batch)

        # Make LLM request with retries
        response_text = None
        for attempt in range(1, self.max_retries + 1):
            try:
                logger.debug(f"[LLM] Attempt {attempt}/{self.max_retries} for {batch.batch_id}")
                response_text = self._call_llm(prompt)
                break
            except Exception as e:
                logger.warning(f"[LLM] Attempt {attempt} failed: {e}")
                if attempt == self.max_retries:
                    raise

        if not response_text:
            raise ValueError("No response from LLM")

        # Parse response
        proposals = self._parse_response(response_text)

        return proposals

    def _build_prompt(self, batch: ContextualBatch) -> str:
        """
        Build structured prompt for LLM.
        
        Prompt is generic and works for any document structure,
        any language, any domain.
        """
        # Format elements
        elements_text = "ELEMENTS TO ANALYZE:\n"
        for elem in batch.elements:
            elements_text += f"\n- ID: {elem.element_id}"
            elements_text += f"\n  Text: {elem.text[:200]}"
            elements_text += f"\n  Type: {elem.docling_type}"
            elements_text += f"\n  Page: {elem.page_number}"
            elements_text += f"\n  Position: {elem.position_on_page}"

        # Format context
        context_text = ""
        if batch.preceding_context:
            context_text += f"\nPRECEDING CONTEXT:\n{batch.preceding_context}"
        if batch.following_context:
            context_text += f"\n\nFOLLOWING CONTEXT:\n{batch.following_context}"
        if batch.document_type_hint:
            context_text += f"\n\nDOCUMENT TYPE: {batch.document_type_hint}"

        # Format ambiguity reason
        reason_text = f"\nAMBIGUITY REASON: {batch.ambiguity_reason}"

        # Main instruction
        instruction = """TASK: Analyze document structure and hierarchy.

For each element, determine:
1. Is it a heading/section title, or regular content?
2. What is its hierarchical level?
   - Level 1: Top-level sections (title, main part, chapter)
   - Level 2: Major sections (article, section, subsection)
   - Level 3: Subpoints (numbered items, bullets, sub-items)
   - Level 4: Regular content (paragraphs, text)
   - null: If not a heading
3. Which previous element (if any) is its parent heading?
   - Only assign a parent if that element is a heading
   - Parent must be a higher level (lower number)
4. Your confidence: resolved (confident), ambiguous (uncertain), or unresolved (can't determine)

IMPORTANT RULES:
- Use ONLY generic structural logic - work for ANY document
- Do NOT hardcode product names, company names, or specific terminology
- Do NOT use content semantics to determine structure (use layout and formatting only)
- If uncertain, mark as "ambiguous" rather than guessing
- Preserve original element ordering - never reorder elements
- A heading must appear BEFORE its content elements
- Do NOT create cycles (A -> B -> A)
- Level 1 elements should be top-level only (rare, usually once per document)
- Consider numbering patterns, font sizes (if available), and position

RESPOND WITH VALID JSON ONLY - no other text.
Use this exact structure for each element in your response array:

{
  "element_id": "string",
  "structural_role": "heading" | "paragraph" | "bullet_point" | "table" | "unknown",
  "heading_level": 1 | 2 | 3 | 4 | null,
  "parent_element_id": "string or null",
  "status": "resolved" | "ambiguous" | "unresolved",
  "reasoning": "string explaining your decision",
  "confidence_score": 0.0 to 1.0
}"""

        # Combine into final prompt
        prompt = f"""{instruction}

{elements_text}

{context_text}

{reason_text}

RESPOND WITH JSON ARRAY ONLY. Example:
[
  {{"element_id": "elem_15", "structural_role": "heading", "heading_level": 2, ...}},
  {{"element_id": "elem_16", "structural_role": "paragraph", "heading_level": null, ...}}
]"""

        return prompt

    def _call_llm(self, prompt: str) -> str:
        """
        Call LLM endpoint and return response text.
        """
        url = f"{self.api_base_url}/chat/completions"

        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "system",
                    "content": "You are a document structure analyzer. Respond with valid JSON only.",
                }
            ],
            "temperature": 0.3,  # Lower temp for consistent structure output
            "top_p": 0.95,
            "max_tokens": 4096,
        }

        # Add user message with prompt
        payload["messages"].append({
            "role": "user",
            "content": prompt,
        })

        logger.debug(f"[LLM] Calling endpoint: {url}")
        logger.debug(f"[LLM] Model: {self.model}")

        response = self.session.post(
            url,
            json=payload,
            timeout=self.timeout,
        )

        if response.status_code != 200:
            error_detail = response.text
            try:
                error_json = response.json()
                error_detail = error_json.get("error", {}).get("message", error_detail)
            except:
                pass
            raise ValueError(f"HTTP {response.status_code}: {error_detail}")

        response_json = response.json()

        # Extract content from response
        try:
            content = response_json["choices"][0]["message"]["content"]
        except (KeyError, IndexError) as e:
            raise ValueError(f"Unexpected response format: {str(e)}")

        return content

    def _parse_response(self, response_text: str) -> List[HierarchyProposal]:
        """
        Parse LLM response and extract hierarchy proposals.
        """
        # Extract JSON from response (may contain explanation text before/after)
        json_start = response_text.find("[")
        json_end = response_text.rfind("]") + 1

        if json_start == -1 or json_end == 0:
            logger.warning(f"[LLM] No JSON array found in response")
            return []

        json_str = response_text[json_start:json_end]

        try:
            data = json.loads(json_str)
        except json.JSONDecodeError as e:
            logger.error(f"[LLM] JSON parse error: {e}")
            logger.debug(f"[LLM] Response text: {response_text[:500]}")
            raise ValueError(f"Invalid JSON in LLM response: {e}")

        if not isinstance(data, list):
            raise ValueError("LLM response must be a JSON array")

        proposals = []
        for item in data:
            try:
                proposal = HierarchyProposal(
                    element_id=item.get("element_id"),
                    structural_role=StructuralRole(item.get("structural_role", "unknown")),
                    heading_level=item.get("heading_level"),
                    parent_element_id=item.get("parent_element_id"),
                    status=ResolutionStatus(item.get("status", "unresolved")),
                    reasoning=item.get("reasoning"),
                    confidence_score=float(item.get("confidence_score", 0.5)),
                )
                proposals.append(proposal)
            except (ValueError, KeyError) as e:
                logger.warning(f"[LLM] Failed to parse proposal: {e}")
                # Skip invalid proposals
                continue

        return proposals


class MockLLMHierarchyClient(LLMHierarchyClient):
    """Mock client for testing (simulates LLM responses without calling API)."""

    def _call_llm(self, prompt: str) -> str:
        """Return mock response."""
        # For testing: return generic hierarchy
        mock_response = """[
  {"element_id": "elem_1", "structural_role": "heading", "heading_level": 1, "parent_element_id": null, "status": "resolved", "reasoning": "Top-level title", "confidence_score": 0.95},
  {"element_id": "elem_2", "structural_role": "paragraph", "heading_level": null, "parent_element_id": "elem_1", "status": "resolved", "reasoning": "Regular content under title", "confidence_score": 0.9}
]"""
        return mock_response


if __name__ == "__main__":
    # Test response parsing
    mock_client = MockLLMHierarchyClient(
        api_base_url="https://mock.api",
        api_key="mock_key",
    )

    test_response = """
    Here's the analysis:
    
    [
      {"element_id": "elem_15", "structural_role": "heading", "heading_level": 2, "parent_element_id": "elem_10", "status": "resolved", "reasoning": "Article heading", "confidence_score": 0.95},
      {"element_id": "elem_16", "structural_role": "paragraph", "heading_level": null, "parent_element_id": "elem_15", "status": "resolved", "reasoning": "Content under article", "confidence_score": 0.9}
    ]
    
    That's the structure.
    """

    proposals = mock_client._parse_response(test_response)
    print(f"Parsed {len(proposals)} proposals")
    for p in proposals:
        print(f"  {p.element_id}: level={p.heading_level}, status={p.status}, confidence={p.confidence_score}")
