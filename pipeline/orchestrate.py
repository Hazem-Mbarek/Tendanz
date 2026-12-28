"""
Unified pipeline orchestrator: Stages 0-6
From PDF input to indexed chunks (480-token max)

This orchestrator runs the complete pipeline with outputs saved only for:
- Stage 2: Extraction (stage 2 JSON)
- Stage 3: Hierarchy (filtered + hierarchical)
- Stage 6: Finalization (JSONL chunks)
"""

import sys
import json
import time
from pathlib import Path
from datetime import datetime
import subprocess

# Add paths
sys.path.insert(0, str(Path(__file__).parent.parent / "backend" / "src" / "pdf_ingestion"))
sys.path.insert(0, str(Path(__file__).parent.parent))

import pdf_inspection


class PipelineOrchestrator:
    """Unified pipeline orchestrator for all stages."""
    
    def __init__(self, pdf_path, pipeline_root=None, config_path=None):
        self.pdf_path = Path(pdf_path)
        self.pipeline_root = Path(pipeline_root) or Path(__file__).parent
        self.config_path = config_path
        self.pdf_stem = self.pdf_path.stem
        
        # Save only: extraction, hierarchy, finalization
        self.stage_dirs = {
            2: self.pipeline_root / "2_extraction" / "outputs",
            3: self.pipeline_root / "3_hierarchy" / "outputs",
            6: self.pipeline_root / "6_chunks" / "outputs",
        }
        
        for d in self.stage_dirs.values():
            d.mkdir(parents=True, exist_ok=True)
        
        self.results = {
            'timestamp': datetime.now().isoformat(),
            'pdf': self.pdf_stem,
            'stages': {}
        }
        
        self.start_time = time.time()
    
    def stage_0_input(self):
        """Stage 0: Input validation."""
        if not self.pdf_path.exists():
            return False, f"PDF not found: {self.pdf_path}"
        
        return True, f"Input ready: {self.pdf_path.name}"
    
    def stage_1_validation(self):
        """Stage 1: PDF validation and inspection."""
        try:
            is_valid, result = pdf_inspection.validate_and_inspect(self.pdf_path)
            
            if not is_valid:
                return False, result.get("error", "Validation failed")
            
            return True, {
                'page_count': result['metadata']['page_count'],
                'file_size_mb': round(result['metadata']['file_size_bytes'] / (1024*1024), 2),
                'hash': result['metadata']['sha256'][:16]
            }
        except Exception as e:
            return False, str(e)
    
    def stage_2_through_6(self):
        """Stages 2-6: Run via integrated pipeline."""
        try:
            # Use the existing run_full_pipeline.py
            ingest_script = Path(__file__).parent.parent / "ingest" / "run_full_pipeline.py"
            
            cmd = [
                sys.executable,
                str(ingest_script),
                str(self.pdf_path),
                str(self.stage_dirs[6]),  # chunks output dir
                "",  # config_path (empty = use default)
                str(self.pipeline_root)  # pass pipeline root
            ]
            
            # Run with captured stdout but let stderr warnings pass through without failing
            result = subprocess.run(cmd, capture_output=False, text=True, timeout=300)
            
            if result.returncode != 0:
                return False, f"Pipeline execution failed"
            
            # Copy final JSONL to stage 6
            source_jsonl = Path(__file__).parent.parent / "data" / "chunks" / f"{self.pdf_stem}.jsonl"
            if source_jsonl.exists():
                dest_jsonl = self.stage_dirs[6] / f"{self.pdf_stem}.jsonl"
                import shutil
                shutil.copy2(source_jsonl, dest_jsonl)
            
            stats = {
                'source': 'run_full_pipeline',
                'status': 'completed'
            }
            
            return True, stats
        except Exception as e:
            return False, str(e)
    
    def run(self):
        """Run all stages."""
        print(f"\n{'='*80}")
        print(f"PIPELINE ORCHESTRATOR: {self.pdf_stem}")
        print(f"{'='*80}\n")
        
        # Stage 0
        success, result = self.stage_0_input()
        if success:
            self.results['stages'][0] = {'name': 'Input', 'status': 'success', 'result': result}
            print(f"[Stage 0] Input: OK")
        else:
            self.results['stages'][0] = {'name': 'Input', 'status': 'error', 'error': result}
            print(f"[Stage 0] Input: FAILED - {result}")
            return False
        
        # Stage 1
        success, result = self.stage_1_validation()
        if success:
            self.results['stages'][1] = {'name': 'Validation', 'status': 'success', 'result': result}
            print(f"[Stage 1] Validation: OK")
            for k, v in result.items():
                print(f"  {k}: {v}")
        else:
            self.results['stages'][1] = {'name': 'Validation', 'status': 'error', 'error': result}
            print(f"[Stage 1] Validation: FAILED - {result}")
            return False
        
        # Stages 2-6 (integrated)
        success, result = self.stage_2_through_6()
        if success:
            self.results['stages'][2] = {'name': 'Extraction→Finalization', 'status': 'success', 'result': result}
            print(f"[Stages 2-6] Chunker Pipeline: OK")
            for k, v in result.items():
                if k != 'source':
                    print(f"  {k}: {v}")
            print(f"  output_dir: pipeline/stage_6_finalization/outputs")
        else:
            self.results['stages'][2] = {'name': 'Extraction→Finalization', 'status': 'error', 'error': result}
            print(f"[Stages 2-6] Chunker Pipeline: FAILED - {result}")
            return False
        
        elapsed = time.time() - self.start_time
        print(f"\n{'='*80}")
        print(f"SUCCESS - Pipeline completed in {elapsed:.1f}s")
        print(f"Outputs saved to:")
        print(f"  - 2_extraction/outputs/   (stage 2 JSON)")
        print(f"  - 3_hierarchy/outputs/    (filtered + hierarchy)")
        print(f"  - 6_chunks/outputs/       (final chunks JSONL)")
        print(f"{'='*80}\n")
        
        return True
    
    def save_results(self):
        """Save pipeline results."""
        results_file = self.pipeline_root / "results.json"
        with open(results_file, 'w') as f:
            json.dump(self.results, f, indent=2)
        return str(results_file)


def main():
    if len(sys.argv) < 2:
        print("Usage: python orchestrate.py <pdf_path> [pipeline_root] [config_path]")
        sys.exit(1)
    
    pdf_path = sys.argv[1]
    pipeline_root = sys.argv[2] if len(sys.argv) > 2 else None
    config_path = sys.argv[3] if len(sys.argv) > 3 else None
    
    orchestrator = PipelineOrchestrator(pdf_path, pipeline_root, config_path)
    success = orchestrator.run()
    orchestrator.save_results()
    
    sys.exit(0 if success else 1)


if __name__ == "__main__":
    main()
