"""
Main pipeline: ingest(pdf_path, product) -> chunks
Orchestrates: parse -> clean -> structure -> chunk
"""

import json
from pathlib import Path
from typing import List, Dict, Tuple

from parse import parse_pdf, compute_doc_id
from clean import clean_parsed_doc
from structure import structure_parsed_doc
from chunk_hierarchical import create_hierarchical_chunks
from group import group_chunks
from postprocess import postprocess_chunks
from chunk_cleanup import cleanup_chunks


class IngestPipeline:
    """Main ingestion pipeline."""
    
    def __init__(self, output_base: str = "data"):
        self.output_base = Path(output_base)
        self.chunks_dir = self.output_base / "chunks"
        self.parsed_dir = self.output_base / "parsed"
        
        # Create directories
        self.chunks_dir.mkdir(parents=True, exist_ok=True)
        self.parsed_dir.mkdir(parents=True, exist_ok=True)
    
    def ingest(self, pdf_path: str, product: str) -> Tuple[List[Dict], str]:
        """
        Main ingestion function.
        Args:
            pdf_path: Path to PDF
            product: Product type (auto, santé SR, santé SNR, MRH)
        
        Returns:
            (chunks, doc_id)
        """
        print(f"[PIPELINE] Ingesting {pdf_path} (product: {product})")
        
        # Step 1: Parse
        print("[STEP 1] Parsing PDF with Docling...")
        parsed_doc = parse_pdf(pdf_path, product)
        print(f"  Parsed {len(parsed_doc['elements'])} elements")
        print(f"  Doc ID: {parsed_doc['doc_id']}")
        
        # Step 2: Clean (sanitize is on hold)
        print("[STEP 2] Cleaning...")
        cleaned_doc = clean_parsed_doc(parsed_doc)
        print(f"  Cleaned to {len(cleaned_doc['elements'])} elements (dropped {len(parsed_doc['elements']) - len(cleaned_doc['elements'])})")
        
        # Step 3: Structure
        print("[STEP 3] Building structure...")
        structured_doc, parents = structure_parsed_doc(cleaned_doc)
        print(f"  Added structure to {len(structured_doc['elements'])} elements")
        
        # Step 4: Hierarchical Chunking
        print("[STEP 4] Creating hierarchical chunks...")
        chunks = create_hierarchical_chunks(structured_doc['elements'])
        print(f"  Generated {len(chunks)} hierarchical chunks")
        
        # Step 5: Group/Merge chunks with same breadcrumb
        print("[STEP 5] Merging chunks with same breadcrumb...")
        chunks = group_chunks(chunks)
        print(f"  After merging: {len(chunks)} chunks")
        
        # Step 5: Post-processing (merge, split, metadata)
        print("[STEP 5] Post-processing chunks...")
        doc_id = parsed_doc['doc_id']
        source_file = Path(pdf_path).name
        before_count = len(chunks)
        chunks = postprocess_chunks(chunks, doc_id, source_file, product)
        
        # Step 6: Cleanup (remove title-only, fix hierarchy)
        print("[STEP 6] Cleaning up chunks...")
        chunks = cleanup_chunks(chunks)
        
        over_800_before = len([c for c in chunks if c.get("token_count", 0) > 800])
        print(f"  After post-processing: {len(chunks)} chunks ({before_count} before)")
        if over_800_before > 0:
            print(f"  Warning: {over_800_before} chunks still over 800 tokens")
        
        # Save chunks
        doc_id = parsed_doc['doc_id']
        source_file = Path(pdf_path).name
        self._save_chunks(chunks, doc_id, source_file)
        
        # Note: parents file no longer created (removed per requirements)
        
        print(f"[PIPELINE] Complete. {len(chunks)} chunks ready for embedding.\n")
        
        return chunks, doc_id
    
    def _save_chunks(self, chunks: List[Dict], doc_id: str, source_file: str = None):
        """Save chunks to JSONL with doc_id and optionally with source filename."""
        # Save with doc_id (original method)
        output_file = self.chunks_dir / f"{doc_id}_chunks.jsonl"
        with open(output_file, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        print(f"  Saved to {output_file}")
        
        # Also save with source filename if provided
        if source_file:
            # Remove .pdf extension and add _chunks.jsonl
            filename_base = Path(source_file).stem
            output_file_named = self.chunks_dir / f"{filename_base}_chunks.jsonl"
            with open(output_file_named, "w", encoding="utf-8") as f:
                for chunk in chunks:
                    f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
            print(f"  Also saved to {output_file_named}")
    
    def _save_parents(self, parents: List[Dict], doc_id: str):
        """Save parent sections for expansion."""
        output_file = self.chunks_dir / f"{doc_id}_parents.jsonl"
        with open(output_file, "w", encoding="utf-8") as f:
            for parent in parents:
                f.write(json.dumps(parent, ensure_ascii=False) + "\n")
        print(f"  Saved {len(parents)} parent sections to {output_file}")


def main():
    """Test pipeline on all four PDFs."""
    pipeline = IngestPipeline()
    
    pdfs = [
        ("data/knowledge/CG1SNR.pdf", "santé SNR"),
        ("data/knowledge/CG2SR.pdf", "santé SR"),
        ("data/knowledge/CG3auto.pdf", "auto"),
        ("data/knowledge/CG4MRH.pdf", "MRH"),
    ]
    
    for pdf_path, product in pdfs:
        try:
            chunks, doc_id = pipeline.ingest(pdf_path, product)
            print(f"✓ {Path(pdf_path).name}: {len(chunks)} chunks\n")
        except Exception as e:
            print(f"✗ {Path(pdf_path).name}: {e}\n")


if __name__ == "__main__":
    main()
