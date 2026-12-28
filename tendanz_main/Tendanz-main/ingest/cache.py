"""
Cache management utilities for Docling documents.
Enables skipping redundant PDF parsing.
"""

import pickle
import hashlib
import os
from pathlib import Path
from typing import Optional, Any
import logging
import json

logger = logging.getLogger(__name__)

# In-memory cache for Docling documents (survives process lifetime)
_memory_cache = {}


class DoclingCache:
    """Manage caching of parsed Docling documents."""
    
    def __init__(self, cache_dir: str = "../data/extraction_cache", ttl_seconds: int = 3600):
        """
        Initialize cache manager.
        
        Args:
            cache_dir: Directory to store cached documents
            ttl_seconds: Time-to-live for cache (default 1 hour)
        """
        self.cache_dir = Path(cache_dir)
        self.ttl_seconds = ttl_seconds
        self.cache_dir.mkdir(parents=True, exist_ok=True)
    
    def _get_cache_key(self, pdf_path: str) -> str:
        """Get unique cache key for a PDF."""
        return str(Path(pdf_path).resolve())
    
    def _get_cache_path(self, pdf_path: str) -> Path:
        """Get cache file path for a PDF."""
        pdf_name = Path(pdf_path).stem
        return self.cache_dir / f"{pdf_name}.pkl"
    
    def _is_cache_valid(self, cache_path: Path, pdf_path: str) -> bool:
        """Check if cache exists and is not stale."""
        if not cache_path.exists():
            return False
        
        # Check TTL
        import time
        cache_age = time.time() - cache_path.stat().st_mtime
        if cache_age > self.ttl_seconds:
            logger.debug(f"Cache expired for {cache_path.name} (age: {cache_age:.0f}s)")
            return False
        
        # Check if PDF was modified after cache
        pdf_mtime = Path(pdf_path).stat().st_mtime
        cache_mtime = cache_path.stat().st_mtime
        if pdf_mtime > cache_mtime:
            logger.debug(f"PDF modified after cache for {Path(pdf_path).name}")
            return False
        
        return True
    
    def get(self, pdf_path: str) -> Optional[Any]:
        """
        Load cached Docling document if available.
        Tries memory cache first (fastest), then disk cache.
        
        Args:
            pdf_path: Path to PDF file
            
        Returns:
            Cached Docling document or None if not cached/expired
        """
        cache_key = self._get_cache_key(pdf_path)
        
        # Try memory cache first (very fast, persists within process)
        if cache_key in _memory_cache:
            logger.debug(f"Loaded {Path(pdf_path).name} from memory cache")
            return _memory_cache[cache_key]
        
        # Try disk cache (slower, but persists across runs)
        cache_path = self._get_cache_path(pdf_path)
        
        if not self._is_cache_valid(cache_path, pdf_path):
            return None
        
        try:
            with open(cache_path, 'rb') as f:
                doc = pickle.load(f)
            logger.debug(f"Loaded cache for {Path(pdf_path).name} from disk")
            # Store in memory cache for future access
            _memory_cache[cache_key] = doc
            return doc
        except Exception as e:
            logger.warning(f"Failed to load cache for {Path(pdf_path).name}: {e}")
            return None
    
    def set(self, pdf_path: str, docling_doc: Any) -> bool:
        """
        Save Docling document to cache.
        Always saves to memory cache (fast), optionally to disk (pickle).
        
        Args:
            pdf_path: Path to PDF file
            docling_doc: Parsed Docling document object
            
        Returns:
            True if saved to memory cache (always), disk save is best-effort
        """
        cache_key = self._get_cache_key(pdf_path)
        
        # Always save to memory cache (fast, reliable)
        _memory_cache[cache_key] = docling_doc
        logger.debug(f"Saved {Path(pdf_path).name} to memory cache")
        
        # Try to save to disk cache (pickle, may fail on non-serializable objects)
        cache_path = self._get_cache_path(pdf_path)
        try:
            with open(cache_path, 'wb') as f:
                pickle.dump(docling_doc, f)
            logger.debug(f"Saved cache for {Path(pdf_path).name} to disk")
        except Exception as e:
            # This is okay - memory cache is enough for single process
            logger.debug(f"Could not save disk cache (memory cache will be used): {e}")
        
        return True
    
    def clear(self, pdf_path: Optional[str] = None) -> bool:
        """
        Clear cache.
        
        Args:
            pdf_path: Specific PDF to clear, or None to clear all
            
        Returns:
            True if successful
        """
        try:
            if pdf_path:
                cache_key = self._get_cache_key(pdf_path)
                if cache_key in _memory_cache:
                    del _memory_cache[cache_key]
                
                cache_path = self._get_cache_path(pdf_path)
                if cache_path.exists():
                    cache_path.unlink()
                logger.debug(f"Cleared cache for {Path(pdf_path).name}")
            else:
                # Clear all cache files
                _memory_cache.clear()
                for cache_file in self.cache_dir.glob("*.pkl"):
                    cache_file.unlink()
                logger.debug(f"Cleared all cache files")
            return True
        except Exception as e:
            logger.warning(f"Failed to clear cache: {e}")
            return False


# Global cache instance
_cache_instance = None


def get_cache(cache_dir: str = "../data/extraction_cache") -> DoclingCache:
    """Get or create global cache instance."""
    global _cache_instance
    if _cache_instance is None:
        _cache_instance = DoclingCache(cache_dir=cache_dir)
    return _cache_instance
