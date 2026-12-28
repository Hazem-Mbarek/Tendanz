"""
Embedding Retrieval - Search stored embeddings for similar chunks
"""

import json
import os
import sys
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from scipy.spatial.distance import cdist

# Handle both relative and standalone imports
try:
    from .rag_config import RAG_CONFIG
    from .query_encoder import QueryEncoder
except ImportError:
    # Standalone execution
    sys.path.insert(0, str(Path(__file__).parent))
    from rag_config import RAG_CONFIG
    from query_encoder import QueryEncoder


class EmbeddingRetrieval:
    """Retrieves relevant chunks from stored embeddings."""
    
    def __init__(self):
        """Initialize retrieval engine."""
        self.query_encoder = QueryEncoder()
        self.top_k = RAG_CONFIG["top_k"]
        self.similarity_threshold = RAG_CONFIG["similarity_threshold"]
        self.embedding_dir = Path(__file__).parent.parent.parent / "pipeline" / "7_embeddings" / "outputs"
        
        print(f"[RAG] Retrieval engine initialized")
        print(f"[RAG] Embeddings directory: {self.embedding_dir}")
    
    def search(
        self,
        query: str,
        file_id: Optional[str] = None,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None
    ) -> List[Dict[str, Any]]:
        """
        Search for chunks similar to the query.
        
        Args:
            query: User query text
            file_id: Optional file ID to filter results
            top_k: Override default top_k
            threshold: Override default similarity threshold
        
        Returns:
            List of matching chunks with scores
        """
        if not query or not query.strip():
            return []
        
        # Use provided values or defaults
        top_k = top_k or self.top_k
        threshold = threshold if threshold is not None else self.similarity_threshold
        
        print(f"[RAG] Searching: '{query[:50]}...'")
        print(f"[RAG] File filter: {file_id or 'all'}, top_k: {top_k}, threshold: {threshold}")
        
        try:
            # Encode query
            query_vector = self.query_encoder.encode(query)
            query_vector = np.array(query_vector, dtype=np.float32)
            
            # Load embeddings
            embeddings_data = self._load_embeddings(file_id)
            
            if not embeddings_data:
                print("[RAG] No embeddings found")
                return []
            
            # Search
            results = self._similarity_search(query_vector, embeddings_data, top_k, threshold)
            
            print(f"[RAG] Found {len(results)} results")
            return results
            
        except Exception as e:
            print(f"[RAG] Search error: {e}")
            raise
    
    def _load_embeddings(self, file_id: Optional[str] = None) -> List[Dict[str, Any]]:
        """
        Load embeddings from JSONL files.
        
        Args:
            file_id: Optional file ID to filter
        
        Returns:
            List of chunks with embeddings
        """
        all_chunks = []
        
        if not self.embedding_dir.exists():
            return []
        
        # Find embedding files
        if file_id:
            # Load specific file
            pattern = f"{file_id}_embedded.jsonl"
            files = [self.embedding_dir / pattern]
            files = [f for f in files if f.exists()]
        else:
            # Load all files
            files = list(self.embedding_dir.glob("*_embedded.jsonl"))
        
        print(f"[RAG] Loading embeddings from {len(files)} file(s)")
        
        for file_path in files:
            try:
                with open(file_path, 'r', encoding='utf-8') as f:
                    for line in f:
                        if line.strip():
                            chunk = json.loads(line)
                            all_chunks.append(chunk)
            except Exception as e:
                print(f"[RAG] Error loading {file_path}: {e}")
                continue
        
        print(f"[RAG] Loaded {len(all_chunks)} chunks")
        return all_chunks
    
    def _similarity_search(
        self,
        query_vector: np.ndarray,
        chunks: List[Dict[str, Any]],
        top_k: int,
        threshold: float
    ) -> List[Dict[str, Any]]:
        """
        Search chunks by cosine similarity.
        
        Args:
            query_vector: 1024-dim query embedding
            chunks: List of chunks with embeddings
            top_k: Number of results
            threshold: Minimum similarity score
        
        Returns:
            Top K results with scores
        """
        if not chunks:
            return []
        
        # Extract embeddings
        embeddings_list = []
        valid_chunks = []
        
        for chunk in chunks:
            if 'embedding' not in chunk:
                continue
            
            emb = chunk['embedding']
            if isinstance(emb, list) and len(emb) == RAG_CONFIG["embedding_dim"]:
                embeddings_list.append(emb)
                valid_chunks.append(chunk)
        
        if not valid_chunks:
            print("[RAG] No valid embeddings found")
            return []
        
        # Convert to numpy array
        embeddings_array = np.array(embeddings_list, dtype=np.float32)
        
        # Compute cosine similarity (1 - cosine_distance)
        # Reshape query for broadcasting
        distances = cdist([query_vector], embeddings_array, metric='cosine')[0]
        similarities = 1 - distances
        
        # Filter by threshold
        valid_indices = np.where(similarities >= threshold)[0]
        
        if len(valid_indices) == 0:
            print(f"[RAG] No results above threshold ({threshold})")
            return []
        
        # Sort by score (descending)
        sorted_indices = valid_indices[np.argsort(-similarities[valid_indices])][:top_k]
        
        # Build results
        results = []
        for idx in sorted_indices:
            chunk = valid_chunks[idx]
            results.append({
                "text": chunk.get("text", ""),
                "score": float(similarities[idx]),
                "metadata": chunk.get("metadata", {}),
                "file_id": chunk.get("file_id", "unknown"),
                "chunk_index": chunk.get("chunk_index", -1),
            })
        
        return results


def search_embeddings(
    query: str,
    file_id: Optional[str] = None,
    top_k: Optional[int] = None
) -> List[Dict[str, Any]]:
    """
    Standalone function to search embeddings.
    
    Args:
        query: User query text
        file_id: Optional file filter
        top_k: Optional top_k override
    
    Returns:
        List of matching chunks
    """
    retriever = EmbeddingRetrieval()
    return retriever.search(query, file_id, top_k)


if __name__ == "__main__":
    # Test
    import sys
    import json
    
    if len(sys.argv) < 2:
        print("Usage: python retrieval.py '<query>' [file_id] [top_k]")
        sys.exit(1)
    
    query = sys.argv[1]
    file_id = sys.argv[2] if len(sys.argv) > 2 else None
    top_k = int(sys.argv[3]) if len(sys.argv) > 3 else 5
    
    results = search_embeddings(query, file_id, top_k)
    
    print(f"\n{'='*80}")
    print(f"SEARCH RESULTS FOR: {query}")
    print(f"{'='*80}\n")
    
    for i, result in enumerate(results, 1):
        print(f"{i}. Score: {result['score']:.4f} | File: {result['file_id']}")
        print(f"   Text: {result['text'][:100]}...")
        print()
    
    # Output JSON for parsing by backend
    print("[JSON_OUTPUT_START]")
    print(json.dumps(results, indent=2))
    print("[JSON_OUTPUT_END]")
