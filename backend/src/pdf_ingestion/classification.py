"""
Automatic Document Classification Module
Infers document type and content category from PDF content.
Designed to work with any French document (not insurance-specific).
"""

from typing import Dict, Any, List
import re


class DocumentClassifier:
    """Classifies PDF documents based on content analysis."""
    
    # Generic document category patterns (not product-specific)
    DOCUMENT_CATEGORY_PATTERNS = {
        "legal_contract": [
            r"contrat", r"convention", r"accord", r"engagement",
            r"parties", r"dispositions", r"conditions", r"obligations"
        ],
        "terms_conditions": [
            r"conditions (générales|particulières)", r"conditions d'utilisation",
            r"clauses", r"règles", r"stipulations", r"modalités"
        ],
        "informational": [
            r"information", r"notice", r"guide", r"fiche", r"document d'information",
            r"conseils", r"recommandations"
        ],
        "policy_benefits": [
            r"garanties", r"protections", r"couvertures", r"bénéfices",
            r"avantages", r"prestations", r"indemnisations"
        ],
        "reference_data": [
            r"tableau", r"barème", r"tarif", r"liste", r"index",
            r"glossaire", r"définitions", r"annexe"
        ],
        "legal_statutes": [
            r"statuts", r"règlement", r"constitution", r"charte",
            r"loi", r"code", r"décret", r"ordonnance"
        ]
    }
    
    # Generic document type patterns
    DOC_TYPE_PATTERNS = {
        "general_conditions": [
            r"conditions générales", r"general conditions", r"cg[\s\-]?[0-9]*",
            r"règles générales", r"dispositions générales", r"principes généraux"
        ],
        "special_conditions": [
            r"conditions spéciales", r"special conditions", r"cs[\s\-]?[0-9]*",
            r"garanties spéciales", r"clauses particulières"
        ],
        "information_notice": [
            r"information notice", r"notice d'information", r"fiche information",
            r"document d'information", r"notice client"
        ],
        "schedule_table": [
            r"schedule", r"tableau des", r"barème", r"montants",
            r"table des", r"récapitulatif", r"synthèse"
        ],
        "appendix": [
            r"appendix|annexe", r"supplement|complément", r"rider|avenant",
            r"addendum", r"document joint"
        ],
        "statutes": [
            r"statuts", r"règlement", r"constitution", r"règlement intérieur",
            r"chartes?", r"règles d'organisation"
        ]
    }
    
    # Responsibility/coverage indicator patterns (generic, not product-specific)
    RESPONSIBILITY_PATTERNS = {
        "partial": [
            r"partielle?", r"franchis", r"reste à charge", r"participation",
            r"débours", r"ticket modérateur", r"copartici"
        ],
        "full": [
            r"intégrale?", r"complète?", r"100%", r"couverture totale",
            r"sans charge", r"sans franchis"
        ]
    }
    
    def __init__(self, text_content: str):
        self.text = text_content.lower()
        self.text_lines = text_content.split('\n')
        self.total_text_length = len(text_content)
    
    def _count_pattern_matches(self, patterns: List[str]) -> int:
        """Count how many patterns match in the text."""
        count = 0
        for pattern in patterns:
            try:
                if re.search(pattern, self.text, re.IGNORECASE):
                    count += 1
            except re.error:
                pass  # Skip invalid regex patterns
        return count
    
    def _extract_evidence(self, patterns: List[str], max_evidence: int = 3) -> List[str]:
        """Extract evidence lines that match the patterns."""
        evidence = []
        seen = set()
        
        # Check first 150 lines for evidence (more thorough than 100)
        for line in self.text_lines[:min(150, len(self.text_lines))]:
            line_lower = line.lower().strip()
            if len(line_lower) < 10 or line_lower in seen:
                continue
            
            for pattern in patterns:
                try:
                    if re.search(pattern, line_lower, re.IGNORECASE):
                        evidence.append(line.strip())
                        seen.add(line_lower)
                        break
                except re.error:
                    pass
            
            if len(evidence) >= max_evidence:
                break
        
        return evidence[:max_evidence]
    
    def classify_document_category(self) -> Dict[str, Any]:
        """
        Classify generic document category.
        Returns what kind of document it is (contract, terms, etc.)
        """
        scores = {}
        evidence_dict = {}
        
        for category, patterns in self.DOCUMENT_CATEGORY_PATTERNS.items():
            score = self._count_pattern_matches(patterns)
            scores[category] = score
            evidence_dict[category] = self._extract_evidence(patterns)
        
        max_score = max(scores.values()) if scores else 0
        
        if max_score == 0:
            return {
                "value": "unknown",
                "confidence": "low",
                "evidence": ["No clear document category indicators found"]
            }
        
        best_matches = [c for c, s in scores.items() if s == max_score]
        
        if len(best_matches) > 1:
            confidence = "low"
            value = "mixed"
        elif max_score >= 4:
            confidence = "high"
            value = best_matches[0]
        elif max_score >= 2:
            confidence = "medium"
            value = best_matches[0]
        else:
            confidence = "low"
            value = best_matches[0]
        
        return {
            "value": value,
            "confidence": confidence,
            "evidence": evidence_dict.get(best_matches[0], [])
        }
    
    def classify_document_type(self) -> Dict[str, Any]:
        """
        Classify specific document type.
        Returns document structural type (conditions, notice, etc.)
        """
        scores = {}
        evidence_dict = {}
        
        for doc_type, patterns in self.DOC_TYPE_PATTERNS.items():
            score = self._count_pattern_matches(patterns)
            scores[doc_type] = score
            evidence_dict[doc_type] = self._extract_evidence(patterns)
        
        max_score = max(scores.values()) if scores else 0
        
        if max_score == 0:
            return {
                "value": "unknown",
                "confidence": "low",
                "evidence": ["No specific document type indicators found"]
            }
        
        best_matches = [d for d, s in scores.items() if s == max_score]
        
        if len(best_matches) > 1:
            confidence = "low"
            value = "mixed"
        elif max_score >= 3:
            confidence = "high"
            value = best_matches[0]
        elif max_score >= 2:
            confidence = "medium"
            value = best_matches[0]
        else:
            confidence = "low"
            value = best_matches[0]
        
        return {
            "value": value,
            "confidence": confidence,
            "evidence": evidence_dict.get(best_matches[0], [])
        }
    
    def classify_coverage_completeness(self) -> str:
        """
        Classify coverage completeness (generic, not product-specific).
        Returns: partial, full, mixed, or unknown
        """
        partial_count = self._count_pattern_matches(self.RESPONSIBILITY_PATTERNS["partial"])
        full_count = self._count_pattern_matches(self.RESPONSIBILITY_PATTERNS["full"])
        
        if partial_count > full_count and partial_count > 0:
            return "partial"
        elif full_count > partial_count and full_count > 0:
            return "full"
        elif partial_count > 0 and full_count > 0:
            return "mixed"
        else:
            return "unknown"
    
    def infer_language(self) -> str:
        """
        Infer document language.
        Primary support: French
        """
        french_markers = [
            r"\bque\b", r"\bde\b", r"\bla\b", r"\ble\b", r"\bet\b",
            r"\bpour\b", r"\bcomme\b", r"\bquantités?\b", r"\bmodalités?\b"
        ]
        
        french_count = sum(1 for marker in french_markers 
                          if re.search(marker, self.text, re.IGNORECASE))
        
        # Simple heuristic: if many common French words, it's French
        if french_count >= 5:
            return "french"
        
        return "unknown"


def classify_document(text_content: str) -> Dict[str, Any]:
    """
    Main function: classify document automatically.
    Returns generic classification results for any French document.
    """
    classifier = DocumentClassifier(text_content)
    
    return {
        "language": classifier.infer_language(),
        "category": classifier.classify_document_category(),
        "document_type": classifier.classify_document_type(),
        "coverage_completeness": classifier.classify_coverage_completeness()
    }

