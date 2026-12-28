#!/usr/bin/env python3
"""
Setup script to pre-download all large models and tools.
Run this once at the start to cache all models locally.
Prevents slow downloads during application testing.

Usage:
    python setup_models.py
"""

import os
import sys
from pathlib import Path

print("=" * 80)
print("MODEL & TOOL SETUP - Pre-downloading all large dependencies")
print("=" * 80)
print()

# Suppress TensorFlow warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'

def setup_embeddings():
    """Download and cache the BGE-M3 embedding model."""
    print("[1/3] Setting up embedding model (BAAI/bge-m3)...")
    print("      This may take 2-5 minutes on first run (~500MB download)")
    print()
    
    try:
        from sentence_transformers import SentenceTransformer
        
        print("      Loading BAAI/bge-m3...")
        model = SentenceTransformer('BAAI/bge-m3')
        model.eval()
        
        # Test encode
        print("      Testing model...")
        test_text = "This is a test embedding"
        embedding = model.encode(test_text)
        
        print(f"      ✓ Model loaded successfully")
        print(f"      ✓ Embedding dimension: {len(embedding)}")
        print(f"      ✓ Cache location: {Path.home() / '.cache' / 'huggingface'}")
        print()
        
    except Exception as e:
        print(f"      ✗ Error loading embedding model: {e}")
        return False
    
    return True


def setup_docling():
    """Download and cache Docling models."""
    print("[2/3] Setting up Docling models...")
    print("      This may take 5-10 minutes (~2GB download)")
    print()
    
    try:
        from docling.document_converter import DocumentConverter
        
        print("      Initializing Docling converter...")
        converter = DocumentConverter()
        
        print("      ✓ Docling initialized successfully")
        print(f"      ✓ Cache location: {Path.home() / '.cache' / 'huggingface'}")
        print()
        
    except Exception as e:
        print(f"      ✗ Error loading Docling: {e}")
        return False
    
    return True


def setup_tokenizer():
    """Download and cache the tokenizer model."""
    print("[3/3] Setting up tokenizer (BAAI/bge-m3)...")
    print("      This may take 1-2 minutes (~100MB download)")
    print()
    
    try:
        from transformers import AutoTokenizer
        
        print("      Loading BAAI/bge-m3 tokenizer...")
        tokenizer = AutoTokenizer.from_pretrained('BAAI/bge-m3')
        
        # Test tokenize
        print("      Testing tokenizer...")
        tokens = tokenizer.encode("This is a test")
        
        print(f"      ✓ Tokenizer loaded successfully")
        print(f"      ✓ Vocab size: {len(tokenizer.vocab)}")
        print(f"      ✓ Cache location: {Path.home() / '.cache' / 'huggingface'}")
        print()
        
    except Exception as e:
        print(f"      ✗ Error loading tokenizer: {e}")
        return False
    
    return True


def main():
    """Run all setup steps."""
    
    success = True
    
    # Check Python version
    if sys.version_info < (3, 8):
        print("✗ Python 3.8+ required")
        sys.exit(1)
    
    print()
    
    # Run all setups
    success &= setup_embeddings()
    success &= setup_docling()
    success &= setup_tokenizer()
    
    # Summary
    print("=" * 80)
    if success:
        print("✓ ALL MODELS SETUP COMPLETE")
        print()
        print("Models cached at:")
        print(f"  {Path.home() / '.cache' / 'huggingface'}")
        print()
        print("Pipeline will now run fast during testing:")
        print("  - 1st PDF: ~40-60 seconds (models already cached)")
        print("  - 2nd+ PDFs: ~15-25 seconds (much faster)")
        print()
        print("=" * 80)
        sys.exit(0)
    else:
        print("✗ SETUP FAILED - Some models could not be downloaded")
        print("   Check your internet connection and try again")
        print("=" * 80)
        sys.exit(1)


if __name__ == "__main__":
    main()
