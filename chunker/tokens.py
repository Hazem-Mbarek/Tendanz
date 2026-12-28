"""Tokenize text using BAAI/bge-m3 model."""

from transformers import AutoTokenizer
import logging

logger = logging.getLogger(__name__)

_tokenizer = None


def init_tokenizer(model_name: str = "BAAI/bge-m3"):
    """Initialize the tokenizer."""
    global _tokenizer
    if _tokenizer is None:
        logger.info(f"Loading tokenizer: {model_name}")
        _tokenizer = AutoTokenizer.from_pretrained(model_name, trust_remote_code=True)
    return _tokenizer


def count_tokens(text: str, model_name: str = "BAAI/bge-m3") -> int:
    """
    Count tokens in text using BAAI/bge-m3 tokenizer.
    
    Args:
        text: Text to tokenize
        model_name: Tokenizer model name
    
    Returns:
        Token count
    """
    tokenizer = init_tokenizer(model_name)
    tokens = tokenizer.encode(text, add_special_tokens=True)
    return len(tokens)


def get_tokenizer(model_name: str = "BAAI/bge-m3"):
    """Get the tokenizer instance."""
    return init_tokenizer(model_name)
