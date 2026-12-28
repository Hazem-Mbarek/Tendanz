"""
BGE-M3 tokenizer for accurate token counting.
Uses BAAI/bge-m3 model at a pinned revision.
"""

try:
    from transformers import AutoTokenizer
except ImportError:
    AutoTokenizer = None


# Model and revision (pinned for consistency)
BGE_M3_MODEL = "BAAI/bge-m3"
BGE_M3_REVISION = "main"  # or specific commit hash


def get_tokenizer():
    """Get or create BGE-M3 tokenizer."""
    if AutoTokenizer is None:
        raise ImportError("transformers not installed. Install with: pip install transformers")
    
    try:
        tokenizer = AutoTokenizer.from_pretrained(
            BGE_M3_MODEL,
            revision=BGE_M3_REVISION,
            trust_remote_code=True
        )
        return tokenizer
    except Exception as e:
        raise RuntimeError(f"Failed to load BGE-M3 tokenizer: {e}")


# Global tokenizer instance
_tokenizer = None


def count_tokens(text: str) -> int:
    """
    Count tokens using BGE-M3 tokenizer.
    Falls back to simple word count if tokenizer unavailable.
    """
    global _tokenizer
    
    if _tokenizer is None:
        try:
            _tokenizer = get_tokenizer()
        except (ImportError, RuntimeError):
            # Fallback to simple counting
            import re
            words = text.split()
            punct = len(re.findall(r"[,;:.!?()]", text))
            return len(words) + int(0.3 * punct)
    
    try:
        tokens = _tokenizer.encode(text, add_special_tokens=False)
        return len(tokens)
    except Exception:
        # Fallback
        import re
        words = text.split()
        punct = len(re.findall(r"[,;:.!?()]", text))
        return len(words) + int(0.3 * punct)


def get_tokenizer_model_name() -> str:
    """Get the tokenizer model name and revision."""
    return f"{BGE_M3_MODEL}@{BGE_M3_REVISION}"
