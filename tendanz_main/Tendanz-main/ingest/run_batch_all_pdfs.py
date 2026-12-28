"""
Batch process all PDFs with stage outputs saved to pipeline_outputs/
"""

import subprocess
import time
from pathlib import Path
from datetime import datetime
from collections import defaultdict

# PDF to product mapping
PDF_MAPPING = {
    "CG1SNR.pdf": "santé SNR",
    "CG2SR.pdf": "santé SR",
    "CG3auto.pdf": "auto",
    "CG4MRH.pdf": "MRH",
}

def run_batch():
    """Run pipeline on all PDFs"""
    
    print("\n" + "=" * 80)
    print("BATCH PDF PIPELINE PROCESSING")
    print("=" * 80)
    print(f"Start time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n")
    
    print("PDFs to process:")
    for pdf_name, product in PDF_MAPPING.items():
        pdf_path = Path("../data/knowledge/files") / pdf_name
        if pdf_path.exists():
            size_mb = pdf_path.stat().st_size / (1024*1024)
            print(f"  OK {pdf_name:20} ({size_mb:6.2f} MB) -> {product}")
        else:
            print(f"  !! {pdf_name:20} NOT FOUND")
    
    print("\n" + "=" * 80 + "\n")
    
    results = {}
    start_time = time.time()
    
    for idx, (pdf_name, product) in enumerate(PDF_MAPPING.items(), 1):
        pdf_path = Path("../data/knowledge/files") / pdf_name
        
        if not pdf_path.exists():
            print(f"[{idx}/4] SKIP: {pdf_name} not found\n")
            results[pdf_name] = {"status": "SKIPPED", "time": 0}
            continue
        
        print(f"[{idx}/4] Processing: {pdf_name}")
        print(f"      Product: {product}")
        print(f"      Start: {datetime.now().strftime('%H:%M:%S')}")
        
        pdf_start = time.time()
        try:
            result = subprocess.run(
                ["python", "run_with_stage_outputs.py", str(pdf_path), product],
                capture_output=True,
                text=True,
                timeout=600
            )
            
            elapsed = time.time() - pdf_start
            
            if result.returncode == 0:
                print(f"      Status: OK PASS ({elapsed/60:.1f} min)\n")
                results[pdf_name] = {"status": "PASS", "time": elapsed}
            else:
                print(f"      Status: FAIL (exit code {result.returncode})")
                print(f"      Error: {result.stderr[:200]}\n")
                results[pdf_name] = {"status": "FAIL", "time": elapsed}
                
        except subprocess.TimeoutExpired:
            elapsed = time.time() - pdf_start
            print(f"      Status: TIMEOUT ({elapsed/60:.1f} min)\n")
            results[pdf_name] = {"status": "TIMEOUT", "time": elapsed}
        except Exception as e:
            elapsed = time.time() - pdf_start
            print(f"      Status: ERROR: {str(e)[:100]}\n")
            results[pdf_name] = {"status": "ERROR", "time": elapsed}
    
    total_elapsed = time.time() - start_time
    
    # Print summary
    print("=" * 80)
    print("BATCH PROCESSING COMPLETE")
    print("=" * 80 + "\n")
    
    print("Results:")
    for pdf_name, result in results.items():
        status = result["status"]
        time_min = result["time"] / 60
        symbol = "OK" if status == "PASS" else "!!"
        print(f"  {symbol} {pdf_name:20} {status:10} ({time_min:6.1f} min)")
    
    passed = sum(1 for r in results.values() if r["status"] == "PASS")
    total = len([r for r in results.values() if r["status"] != "SKIPPED"])
    
    print(f"\nSummary: {passed}/{total} passed")
    print(f"Total time: {total_elapsed/60:.1f} minutes")
    
    # Output locations
    print("\nOutput Locations:")
    print(f"  Root: pipeline_outputs/")
    print(f"  |-- stage_1_extraction/     (JSON)")
    print(f"  |-- stage_2_structure/      (JSON)")
    print(f"  |-- stage_3_chunks/         (JSONL)")
    print(f"  |-- stage_4_merged/         (JSONL)")
    print(f"  |-- stage_5_final/          (JSONL)")
    
    print(f"\nEnd time: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 80 + "\n")


if __name__ == "__main__":
    run_batch()
