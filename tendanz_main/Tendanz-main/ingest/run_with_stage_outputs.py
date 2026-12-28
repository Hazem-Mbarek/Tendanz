"""
Enhanced pipeline runner that saves output for each stage (1-5).
Outputs saved to pipeline_outputs/ folder in root.
"""

import sys
import json
import logging
from pathlib import Path
from typing import Tuple, List, Dict
import time
from datetime import datetime

from pdf_stripper import PDFStripper
from parse import parse_pdf, compute_doc_id
from structure import structure_parsed_doc
from chunk_hierarchical import create_hierarchical_chunks
from group import group_chunks
from postprocess import postprocess_chunks

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


class PipelineOutputManager:
    """Manage outputs for each pipeline stage"""
    
    def __init__(self, root_output_dir: str = "pipeline_outputs"):
        self.root_dir = Path(root_output_dir)
        self.root_dir.mkdir(parents=True, exist_ok=True)
        
        # Create subdirectories for each stage
        self.stage_dirs = {
            1: self.root_dir / "stage_1_extraction",
            2: self.root_dir / "stage_2_structure",
            3: self.root_dir / "stage_3_chunks",
            4: self.root_dir / "stage_4_merged",
            5: self.root_dir / "stage_5_final",
        }
        
        for dir_path in self.stage_dirs.values():
            dir_path.mkdir(parents=True, exist_ok=True)
    
    def save_stage_1_extraction(self, parsed_doc: Dict, pdf_stem: str) -> Path:
        """Save stage 1 extraction output"""
        output_file = self.stage_dirs[1] / f"{pdf_stem}_stage1_extraction.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(parsed_doc, f, ensure_ascii=False, indent=2)
        logger.info(f"  [Stage 1] Saved: {output_file.name}")
        return output_file
    
    def save_stage_2_structure(self, structured_doc: Dict, pdf_stem: str) -> Path:
        """Save stage 2 structure output"""
        output_file = self.stage_dirs[2] / f"{pdf_stem}_stage2_structure.json"
        with open(output_file, 'w', encoding='utf-8') as f:
            json.dump(structured_doc, f, ensure_ascii=False, indent=2)
        logger.info(f"  [Stage 2] Saved: {output_file.name}")
        return output_file
    
    def save_stage_3_chunks(self, chunks: List[Dict], pdf_stem: str) -> Path:
        """Save stage 3 hierarchical chunks (JSONL)"""
        output_file = self.stage_dirs[3] / f"{pdf_stem}_stage3_chunks.jsonl"
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        logger.info(f"  [Stage 3] Saved: {output_file.name} ({len(chunks)} chunks)")
        return output_file
    
    def save_stage_4_merged(self, chunks: List[Dict], pdf_stem: str) -> Path:
        """Save stage 4 merged chunks (JSONL)"""
        output_file = self.stage_dirs[4] / f"{pdf_stem}_stage4_merged.jsonl"
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        logger.info(f"  [Stage 4] Saved: {output_file.name} ({len(chunks)} chunks)")
        return output_file
    
    def save_stage_5_final(self, chunks: List[Dict], pdf_stem: str) -> Path:
        """Save stage 5 final chunks (JSONL)"""
        output_file = self.stage_dirs[5] / f"{pdf_stem}_stage5_final.jsonl"
        with open(output_file, 'w', encoding='utf-8') as f:
            for chunk in chunks:
                f.write(json.dumps(chunk, ensure_ascii=False) + '\n')
        logger.info(f"  [Stage 5] Saved: {output_file.name} ({len(chunks)} chunks)")
        return output_file


def run_pipeline_with_outputs(pdf_path: str, product: str) -> Tuple[List[Dict], str]:
    """
    Run full pipeline and save outputs at each stage.
    
    Args:
        pdf_path: Path to PDF file
        product: Product type (auto, santé SR, santé SNR, MRH)
    
    Returns:
        (final_chunks, doc_id)
    """
    pdf_path = Path(pdf_path).resolve()
    pdf_stem = pdf_path.stem
    
    if not pdf_path.exists():
        print(f"[ERROR] File not found: {pdf_path}")
        return [], ""
    
    # Initialize output manager
    output_mgr = PipelineOutputManager()
    
    print("=" * 80)
    print(f"PDF: {pdf_path.name}")
    print(f"Product: {product}")
    print(f"Output: {output_mgr.root_dir}")
    print("=" * 80)
    
    # Stage 0: Strip (don't save output)
    print("\n[STAGE 0] Strip Non-Page Content")
    stripper = PDFStripper(str(pdf_path))
    cleaned_pdf_path, strip_report = stripper.strip_and_save()
    removed_count = sum(1 for v in strip_report.values() if v)
    print(f"  [+] Non-page content removed: {removed_count}")
    pdf_path_to_use = cleaned_pdf_path if cleaned_pdf_path != str(pdf_path) else pdf_path
    
    # Stage 1: Parse
    print("\n[STAGE 1] Parse PDF (Docling OCR)")
    parsed_doc = parse_pdf(str(pdf_path_to_use), product, ocr_enabled=True)
    print(f"  [+] Elements extracted: {len(parsed_doc['elements'])}")
    print(f"  [+] Doc ID: {parsed_doc['doc_id'][:16]}...")
    print(f"  [+] Pages: {parsed_doc.get('total_pages', '?')}")
    output_mgr.save_stage_1_extraction(parsed_doc, pdf_stem)
    
    doc_id = parsed_doc['doc_id']
    source_file = Path(pdf_path).name
    
    # Stage 2: Structure
    print("\n[STAGE 2] Build Structure (Hierarchy)")
    structured_doc, parents = structure_parsed_doc(parsed_doc)
    print(f"  [+] Elements with structure: {len(structured_doc['elements'])}")
    
    # Print heading tree for verification
    from structure import print_heading_tree
    print_heading_tree(structured_doc, pdf_stem)
    
    output_mgr.save_stage_2_structure(structured_doc, pdf_stem)
    
    # Stage 3: Hierarchical Chunking
    print("\n[STAGE 3] Create Hierarchical Chunks")
    chunks_stage3 = create_hierarchical_chunks(structured_doc['elements'])
    print(f"  [+] Hierarchical chunks: {len(chunks_stage3)}")
    output_mgr.save_stage_3_chunks(chunks_stage3, pdf_stem)
    
    # Stage 4: Merge Similar
    print("\n[STAGE 4] Merge Similar Chunks")
    before_merge = len(chunks_stage3)
    chunks_stage4 = group_chunks(chunks_stage3)
    merged_count = before_merge - len(chunks_stage4)
    print(f"  [+] Chunks after merge: {len(chunks_stage4)}")
    print(f"  [!] {merged_count} chunks merged ({100*merged_count//before_merge}%)")
    output_mgr.save_stage_4_merged(chunks_stage4, pdf_stem)
    
    # Stage 5: Post-Process
    print("\n[STAGE 5] Post-Process & Finalize")
    before_postprocess = len(chunks_stage4)
    chunks_stage5 = postprocess_chunks(chunks_stage4, doc_id, source_file, product)
    print(f"  [+] Final chunks: {len(chunks_stage5)}")
    
    # Check for oversized chunks
    over_800 = [c for c in chunks_stage5 if c.get("token_count", 0) > 800]
    if over_800:
        print(f"  [!] {len(over_800)} chunks > 800 tokens (acceptable)")
    
    total_tokens = sum(c.get("token_count", 0) for c in chunks_stage5)
    avg_tokens = total_tokens / len(chunks_stage5) if chunks_stage5 else 0
    print(f"  [+] Total tokens: {total_tokens}")
    print(f"  [+] Avg per chunk: {avg_tokens:.0f} tokens")
    
    output_mgr.save_stage_5_final(chunks_stage5, pdf_stem)
    
    # Summary
    print("\n" + "=" * 80)
    print("PIPELINE COMPLETE")
    print("=" * 80)
    print(f"Input:  {pdf_path.name}")
    print(f"Output: {output_mgr.root_dir.name}/")
    print(f"  Stage 1: {pdf_stem}_stage1_extraction.json")
    print(f"  Stage 2: {pdf_stem}_stage2_structure.json")
    print(f"  Stage 3: {pdf_stem}_stage3_chunks.jsonl ({len(chunks_stage3)} chunks)")
    print(f"  Stage 4: {pdf_stem}_stage4_merged.jsonl ({len(chunks_stage4)} chunks)")
    print(f"  Stage 5: {pdf_stem}_stage5_final.jsonl ({len(chunks_stage5)} chunks)")
    print(f"Chunks: {len(chunks_stage5)} | Tokens: {total_tokens} | Avg: {avg_tokens:.0f}")
    print("=" * 80 + "\n")
    
    return chunks_stage5, doc_id


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print("Usage: python run_with_stage_outputs.py <pdf_path> <product>")
        print("  Example: python run_with_stage_outputs.py ../data/knowledge/files/CG4MRH.pdf MRH")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    product = sys.argv[2] if len(sys.argv) > 2 else "unknown"
    
    start_time = time.time()
    chunks, doc_id = run_pipeline_with_outputs(pdf_path, product)
    elapsed = time.time() - start_time
    
    print(f"Total time: {elapsed/60:.1f} minutes\n")
