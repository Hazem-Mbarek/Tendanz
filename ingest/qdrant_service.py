#!/usr/bin/env python3
"""
Qdrant vector database service for storing and retrieving embeddings.
Handles all operations related to storing BGE-M3 embeddings (1024-dim).
Uses persistent file-based storage (SQLite) instead of in-memory.
"""

import os
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from qdrant_client import QdrantClient
from qdrant_client.models import Distance, VectorParams, PointStruct
import logging

logger = logging.getLogger(__name__)


class QdrantService:
    """Service for managing embeddings in Qdrant vector database."""
    
    def __init__(
        self,
        db_path: str = ".qdrant_storage",
        collection_name: str = "embeddings"
    ):
        """
        Initialize Qdrant service with persistent file storage.
        
        Args:
            db_path: Path to persistent Qdrant storage directory
            collection_name: Name of the collection to use
        """
        self.db_path = db_path
        self.collection_name = collection_name
        self.embedding_dim = 1024  # BGE-M3 embedding dimension
        
        # Create storage directory if it doesn't exist
        Path(self.db_path).mkdir(parents=True, exist_ok=True)
        
        try:
            # Use persistent file storage (requires path)
            self.client = QdrantClient(path=db_path)
            logger.info(f"Connected to Qdrant persistent storage at {db_path}")
            print(f"[QDRANT] Connected to persistent storage at {db_path}")
        except Exception as e:
            logger.error(f"Failed to connect to Qdrant: {e}")
            raise
        
        self._ensure_collection()
    
    def _ensure_collection(self) -> None:
        """Create collection if it doesn't exist."""
        try:
            self.client.get_collection(self.collection_name)
            logger.info(f"Collection '{self.collection_name}' exists")
        except Exception:
            logger.info(f"Creating collection '{self.collection_name}'...")
            self.client.create_collection(
                collection_name=self.collection_name,
                vectors_config=VectorParams(
                    size=self.embedding_dim,
                    distance=Distance.COSINE
                ),
            )
            logger.info(f"Collection '{self.collection_name}' created")
    
    def store_embeddings(
        self,
        file_id: str,
        chunks: List[Dict[str, Any]]
    ) -> int:
        """
        Store embeddings from chunks into Qdrant.
        
        Args:
            file_id: Unique identifier for the file (e.g., filename without extension)
            chunks: List of chunk dictionaries with 'embedding' field
        
        Returns:
            Number of embeddings stored
        """
        if not chunks:
            logger.warning(f"No chunks to store for {file_id}")
            return 0
        
        # First, delete any existing embeddings for this file_id to avoid duplicates
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="file_id",
                        match=MatchValue(value=file_id)
                    )
                ]
            )
            
            self.client.delete(
                collection_name=self.collection_name,
                points_selector=filter_condition
            )
            logger.info(f"Deleted existing embeddings for {file_id}")
        except Exception as e:
            logger.warning(f"Could not delete existing embeddings for {file_id}: {e}")
        
        points = []
        
        for idx, chunk in enumerate(chunks):
            if 'embedding' not in chunk:
                logger.warning(f"Chunk {idx} in {file_id} has no embedding, skipping")
                continue
            
            # Create unique point ID: hash of file_id + chunk_index
            # Use absolute value and modulo to ensure positive int
            point_id = abs(hash(f"{file_id}_{idx}")) % (2**31 - 1)
            
            # Store metadata along with the vector
            payload = {
                "file_id": file_id,
                "chunk_index": idx,
                "text": chunk.get("text", ""),
                "metadata": chunk.get("metadata", {}),
            }
            
            point = PointStruct(
                id=point_id,
                vector=chunk["embedding"],
                payload=payload
            )
            points.append(point)
        
        if not points:
            logger.warning(f"No valid points to store for {file_id}")
            return 0
        
        try:
            self.client.upsert(
                collection_name=self.collection_name,
                points=points
            )
            logger.info(f"Stored {len(points)} embeddings for {file_id}")
            return len(points)
        except Exception as e:
            logger.error(f"Error storing embeddings for {file_id}: {e}")
            raise
    
    def search(
        self,
        query_vector: List[float],
        limit: int = 5,
        file_id: Optional[str] = None,
        score_threshold: float = 0.0
    ) -> List[Dict[str, Any]]:
        """
        Search for similar embeddings.
        
        Args:
            query_vector: Query embedding (1024-dim)
            limit: Maximum number of results
            file_id: Optional file_id to filter results
            score_threshold: Minimum similarity score (0-1 for cosine)
        
        Returns:
            List of search results with text, metadata, and similarity score
        """
        try:
            # Build query filter if file_id is provided
            query_filter = None
            if file_id:
                from qdrant_client.models import Filter, FieldCondition, MatchValue
                query_filter = Filter(
                    must=[
                        FieldCondition(
                            key="file_id",
                            match=MatchValue(value=file_id)
                        )
                    ]
                )
            
            results = self.client.query_points(
                collection_name=self.collection_name,
                query=query_vector,
                query_filter=query_filter,
                limit=limit,
                score_threshold=score_threshold
            )
            
            # Format results
            formatted_results = []
            for result in results.points:
                formatted_results.append({
                    "id": result.id,
                    "score": result.score,
                    "text": result.payload.get("text", ""),
                    "file_id": result.payload.get("file_id", ""),
                    "chunk_index": result.payload.get("chunk_index", -1),
                    "metadata": result.payload.get("metadata", {}),
                })
            
            return formatted_results
        
        except Exception as e:
            logger.error(f"Error searching embeddings: {e}")
            raise
    
    def delete_by_file(self, file_id: str) -> int:
        """
        Delete all embeddings for a specific file.
        
        Args:
            file_id: File identifier
        
        Returns:
            Number of points deleted
        """
        try:
            from qdrant_client.models import Filter, FieldCondition, MatchValue
            
            filter_condition = Filter(
                must=[
                    FieldCondition(
                        key="file_id",
                        match=MatchValue(value=file_id)
                    )
                ]
            )
            
            result = self.client.delete(
                collection_name=self.collection_name,
                points_selector=filter_condition
            )
            
            logger.info(f"Deleted embeddings for {file_id}")
            return 1  # Return 1 to indicate success
        
        except Exception as e:
            logger.error(f"Error deleting embeddings for {file_id}: {e}")
            raise
    
    def get_stats(self) -> Dict[str, Any]:
        """Get collection statistics."""
        try:
            collection_info = self.client.get_collection(self.collection_name)
            return {
                "collection_name": self.collection_name,
                "point_count": collection_info.points_count,
                "vector_size": self.embedding_dim,
                "distance": "cosine"
            }
        except Exception as e:
            logger.error(f"Error getting stats: {e}")
            raise


def get_qdrant_service() -> QdrantService:
    """
    Factory function to get or create Qdrant service.
    Uses environment variables for configuration.
    
    Environment variables:
    - QDRANT_DB_PATH: Path to persistent storage (default: .qdrant_storage in ingest dir)
    - QDRANT_COLLECTION: Collection name (default: embeddings)
    """
    # Use absolute path in ingest directory for consistency
    ingest_dir = Path(__file__).parent
    default_db_path = str(ingest_dir / ".qdrant_storage")
    
    db_path = os.getenv("QDRANT_DB_PATH", default_db_path)
    collection = os.getenv("QDRANT_COLLECTION", "embeddings")
    
    return QdrantService(db_path=db_path, collection_name=collection)

