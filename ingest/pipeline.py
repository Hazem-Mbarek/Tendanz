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
from chunk import chunk_structured_doc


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
        
        # Step 4: Chunk
        print("[STEP 4] Chunking...")
        chunks = chunk_structured_doc(structured_doc)
        print(f"  Generated {len(chunks)} chunks")
        
        # Save chunks
        doc_id = parsed_doc['doc_id']
        self._save_chunks(chunks, doc_id)
        
        # Save parents for expansion
        if parents:
            self._save_parents(parents, doc_id)
        
        print(f"[PIPELINE] Complete. {len(chunks)} chunks ready for embedding.\n")
        
        return chunks, doc_id
    
    def _save_chunks(self, chunks: List[Dict], doc_id: str):
        """Save chunks to JSONL."""
        output_file = self.chunks_dir / f"{doc_id}_chunks.jsonl"
        with open(output_file, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        print(f"  Saved to {output_file}")
    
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
