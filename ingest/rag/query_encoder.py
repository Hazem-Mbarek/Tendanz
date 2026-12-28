"""
Query Encoder - Encodes user prompts to 1024-dim BGE-M3 embeddings
"""

import os
import sys
from pathlib import Path
from typing import List
import numpy as np

try:
    from sentence_transformers import SentenceTransformer
except ImportError:
    raise ImportError("sentence-transformers required: pip install sentence-transformers")

# Handle both relative and standalone imports
try:
    from .rag_config import RAG_CONFIG
except ImportError:
    # Standalone execution
    sys.path.insert(0, str(Path(__file__).parent))
    from rag_config import RAG_CONFIG


class QueryEncoder:
    """Encodes user queries to embeddings for RAG retrieval."""
    
    def __init__(self):
        """Initialize the query encoder with BGE-M3 model."""
        self.model_name = RAG_CONFIG["embedding_model"]
        self.embedding_dim = RAG_CONFIG["embedding_dim"]
        
        # Set cache environment
        os.environ['HF_HOME'] = str(os.path.expanduser('~/.cache/huggingface'))
        
        # Load model
        print(f"[RAG] Loading query encoder: {self.model_name}")
        self.model = SentenceTransformer(self.model_name, device='cuda')
        self.model.eval()
        print(f"[RAG] Query encoder loaded (dim: {self.embedding_dim})")
    
    def encode(self, query: str) -> List[float]:
        """
        Encode a user query to a 1024-dim vector.
        
        Args:
            query: User query text
        
        Returns:
            List of 1024 floats representing the query embedding
        """
        if not query or not query.strip():
            raise ValueError("Query cannot be empty")
        
        # Encode query
        embedding = self.model.encode(query, convert_to_numpy=True)
        
        # Validate dimension
        if len(embedding) != self.embedding_dim:
            raise ValueError(
                f"Unexpected embedding dimension: {len(embedding)} "
                f"(expected {self.embedding_dim})"
            )
        
        return embedding.tolist()
    
    def encode_batch(self, queries: List[str]) -> List[List[float]]:
        """
        Encode multiple queries.
        
        Args:
            queries: List of query texts
        
        Returns:
            List of embeddings
        """
        if not queries:
            raise ValueError("Queries list cannot be empty")
        
        embeddings = self.model.encode(queries, convert_to_numpy=True)
        return [emb.tolist() for emb in embeddings]


def encode_query(query: str) -> List[float]:
    """
    Standalone function to encode a single query.
    Creates encoder instance on demand.
    
    Args:
        query: User query text
    
    Returns:
        1024-dim embedding
    """
    encoder = QueryEncoder()
    return encoder.encode(query)


if __name__ == "__main__":
    # Test
    import sys
    
    if len(sys.argv) < 2:
        print("Usage: python query_encoder.py '<query_text>'")
        sys.exit(1)
    
    query = sys.argv[1]
    embedding = encode_query(query)
    
    print(f"\nQuery: {query}")
    print(f"Embedding dimension: {len(embedding)}")
    print(f"Sample values: {embedding[:5]}...")
