"""
Main pipeline: ingest(pdf_path, product) -> chunks
Orchestrates: parse -> clean -> structure -> chunk

Supports optional LLM-assisted hierarchy resolution.
"""

import json
import time
import logging
import os
from pathlib import Path
from typing import List, Dict, Tuple, Optional

# Suppress verbose warnings
os.environ['TF_CPP_MIN_LOG_LEVEL'] = '3'
logging.getLogger("RapidOCR").setLevel(logging.ERROR)
logging.getLogger("docling").setLevel(logging.ERROR)
logging.getLogger("tensorflow").setLevel(logging.ERROR)

from parse import parse_pdf, compute_doc_id
from structure import structure_parsed_doc
from pdf_stripper import PDFStripper
from chunk_hierarchical import create_hierarchical_chunks
from group import group_chunks
from postprocess import postprocess_chunks

logger = logging.getLogger(__name__)


class ProgressLogger:
    """Helper for consistent progress logging with timings."""
    
    def __init__(self):
        self.start_time = time.time()
        self.step_times = {}
    
    def step(self, step_num: int, title: str, details: str = ""):
        """Log step start."""
        elapsed = time.time() - self.start_time
        status = f"[{elapsed:.1f}s]"
        print(f"\n  [STEP {step_num}] {title} {status}")
        if details:
            print(f"       {details}")
        return time.time()
    
    def result(self, metric: str, value, unit: str = ""):
        """Log result metric."""
        print(f"       [+] {metric}: {value} {unit}".rstrip())
    
    def warning(self, msg: str):
        """Log warning."""
        print(f"       [!] {msg}")
    
    def complete(self, msg: str = ""):
        """Log completion."""
        total = time.time() - self.start_time
        print(f"\n  >>> Complete in {total:.1f}s {msg}")
    
    def section(self, title: str):
        """Log section header."""
        print(f"\n{'='*70}")
        print(f"  {title}")
        print(f"{'='*70}")


class IngestPipeline:
    """Main ingestion pipeline with optional LLM hierarchy refinement."""
    
    def __init__(
        self,
        output_base: str = "data",
        extraction_output_dir: str = None,
        chunks_output_dir: str = None,
        threats_output_dir: str = None,
    ):
        """
        Args:
            output_base: Base directory for output files
            extraction_output_dir: Where to save extraction results
            chunks_output_dir: Where to save chunk results
            threats_output_dir: Where to save threat detection logs
        """
        self.output_base = Path(output_base)
        
        # Custom output directories
        self.extraction_dir = Path(extraction_output_dir) if extraction_output_dir else self.output_base / "extracted"
        self.chunks_dir = Path(chunks_output_dir) if chunks_output_dir else self.output_base / "chunks"
        self.threats_dir = Path(threats_output_dir) if threats_output_dir else self.output_base / "threats"
        self.parsed_dir = self.output_base / "parsed"
        
        # Create directories
        self.extraction_dir.mkdir(parents=True, exist_ok=True)
        self.chunks_dir.mkdir(parents=True, exist_ok=True)
        self.threats_dir.mkdir(parents=True, exist_ok=True)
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
        log = ProgressLogger()
        
        # Header
        pdf_name = Path(pdf_path).name
        log.section(f"PDF Ingestion: {pdf_name}")
        print(f"  Product: {product}")
        print(f"  File: {pdf_path}")
        
        # Step 0: Strip non-page content (metadata, annotations, scripts, etc.)
        step_0_start = log.step(0, "Strip Non-Page Content", "Remove metadata, XMP, bookmarks, annotations, form fields, attachments, links, scripts")
        stripper = PDFStripper(pdf_path)
        cleaned_pdf_path, strip_report = stripper.strip_and_save()
        
        # Print what was removed
        if any(strip_report.values()):
            print(stripper.report_string())
            removed_count = sum(1 for v in strip_report.values() if v)
            log.result("Non-page content removed", removed_count)
        else:
            log.result("Non-page content", "None found")
        
        # Use cleaned PDF or original if no changes
        pdf_path_to_use = cleaned_pdf_path if cleaned_pdf_path != str(pdf_path) else pdf_path
        
        # Step 1: Parse
        step1_start = log.step(1, "Parse PDF", "Docling extraction (OCR mode)")
        parsed_doc = parse_pdf(pdf_path_to_use, product, ocr_enabled=True)
        log.result("Elements extracted", len(parsed_doc['elements']))
        log.result("Doc ID", parsed_doc['doc_id'][:16] + "...")
        log.result("Pages", parsed_doc.get('total_pages', '?'))
        
        # Save extraction output
        doc_id = parsed_doc['doc_id']
        source_file = Path(pdf_path).name
        self._save_extraction(parsed_doc, doc_id, source_file)
        
        # Step 2: Structure (build hierarchy only)
        step2_start = log.step(2, "Build Structure", "Add breadcrumb hierarchy")
        
        try:
            structured_doc, parents = structure_parsed_doc(parsed_doc)
            
        except Exception as e:
            logger.error(f"[PIPELINE] Structure building failed: {e}")
            raise
        
        log.result("Elements with structure", len(structured_doc['elements']))
        
        # Step 3: Hierarchical Chunking
        step3_start = log.step(3, "Create Chunks", "Hierarchical chunking")
        chunks = create_hierarchical_chunks(structured_doc['elements'])
        log.result("Hierarchical chunks", len(chunks))
        
        # Step 4: Group/Merge
        step4_start = log.step(4, "Merge Similar", "Group chunks with same breadcrumb")
        before_merge = len(chunks)
        chunks = group_chunks(chunks)
        log.result("Chunks after merge", len(chunks))
        log.warning(f"{before_merge - len(chunks)} chunks merged")
        
        # Step 5: Post-processing
        step5_start = log.step(5, "Post-Process", "Split oversized, add metadata")
        doc_id = parsed_doc['doc_id']
        source_file = Path(pdf_path).name
        before_postprocess = len(chunks)
        chunks = postprocess_chunks(chunks, doc_id, source_file, product)
        log.result("Final chunks", len(chunks))
        
        # Check for oversized chunks
        over_800 = [c for c in chunks if c.get("token_count", 0) > 800]
        if over_800:
            log.warning(f"{len(over_800)} chunks still > 800 tokens (acceptable)")
        
        total_tokens = sum(c.get("token_count", 0) for c in chunks)
        avg_tokens = total_tokens / len(chunks) if chunks else 0
        log.result("Total tokens", total_tokens, "")
        log.result("Avg per chunk", f"{avg_tokens:.0f}", "tokens")
        
        # Save chunks
        self._save_chunks(chunks, doc_id, source_file)
        
        log.complete(f"-> {len(chunks)} chunks ready")
        
        return chunks, doc_id
    
    def _save_extraction(self, parsed_doc: Dict, doc_id: str, source_file: str):
        """Save extraction output."""
        output_file = self.extraction_dir / f"{doc_id}_extraction.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(parsed_doc, f, ensure_ascii=False, indent=2)
        print(f"       [+] Extraction saved: {output_file.name}")
    
    def _save_chunks(self, chunks: List[Dict], doc_id: str, source_file: str = None):
        """Save chunks to JSONL with doc_id and optionally with source filename."""
        # Save with doc_id
        output_file = self.chunks_dir / f"{doc_id}_chunks.jsonl"
        with open(output_file, "w", encoding="utf-8") as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
        print(f"       [+] Saved: {output_file.name}")
        
        # Also save with source filename if provided
        if source_file:
            filename_base = Path(source_file).stem
            output_file_named = self.chunks_dir / f"{filename_base}_chunks.jsonl"
            with open(output_file_named, "w", encoding="utf-8") as f:
                for chunk in chunks:
                    f.write(json.dumps(chunk, ensure_ascii=False) + "\n")
            print(f"       [+] Saved: {output_file_named.name}")
    
    def _save_threats(self, doc_id: str, injection_summary: Dict):
        """Save threat detection log."""
        if not injection_summary or injection_summary.get("total_injections", 0) == 0:
            return
        
        output_file = self.threats_dir / f"{doc_id}_threats.json"
        with open(output_file, "w", encoding="utf-8") as f:
            json.dump(injection_summary, f, ensure_ascii=False, indent=2)
        print(f"       [+] Threats logged: {output_file.name}")
    
    def _save_parents(self, parents: List[Dict], doc_id: str):
        """Save parent sections for expansion."""
        output_file = self.chunks_dir / f"{doc_id}_parents.jsonl"
        with open(output_file, "w", encoding="utf-8") as f:
            for parent in parents:
                f.write(json.dumps(parent, ensure_ascii=False) + "\n")
        print(f"  Saved {len(parents)} parent sections to {output_file}")


def main():
    """Test pipeline on all four PDFs."""
    # Initialize with LLM hierarchy disabled by default (can be enabled via env var)
    use_llm = os.getenv("USE_LLM_HIERARCHY", "false").lower() == "true"
    
    pipeline = IngestPipeline(
        use_llm_hierarchy=use_llm,
    )
    
    pdfs = [
        ("data/knowledge/CG1SNR.pdf", "santé SNR"),
        ("data/knowledge/CG2SR.pdf", "santé SR"),
        ("data/knowledge/CG3auto.pdf", "auto"),
        ("data/knowledge/CG4MRH.pdf", "MRH"),
    ]
    
    total_start = time.time()
    total_chunks = 0
    
    for idx, (pdf_path, product) in enumerate(pdfs, 1):
        try:
            chunks, doc_id = pipeline.ingest(pdf_path, product)
            total_chunks += len(chunks)
        except Exception as e:
            print(f"\n  ERROR: {e}")
            import traceback
            traceback.print_exc()
    
    # Final summary
    total_time = time.time() - total_start
    print(f"\n{'='*70}")
    print(f"  BATCH COMPLETE")
    print(f"{'='*70}")
    print(f"  PDFs processed: {len(pdfs)}")
    print(f"  Total chunks: {total_chunks}")
    print(f"  Total time: {total_time:.1f}s")
    print(f"  Avg per PDF: {total_time/len(pdfs):.1f}s")
    print(f"{'='*70}\n")


if __name__ == "__main__":
    main()
