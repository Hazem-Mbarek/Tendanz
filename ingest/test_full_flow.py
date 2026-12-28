#!/usr/bin/env python3
"""
Test full Qdrant flow: load embeddings, encode query, search
"""

import os
import sys
import json
import subprocess
from pathlib import Path

def run_command(script, args):
    """Run a Python script and return stdout"""
    cmd = ["python", script] + args
    print(f"\n[TEST] Running: {' '.join(cmd)}")
    
    result = subprocess.run(cmd, capture_output=True, text=True, cwd=".")
    
    if result.returncode != 0:
        print(f"[ERROR] Exit code: {result.returncode}")
        print(f"[ERROR] Stderr: {result.stderr}")
        return None
    
    return result.stdout


def test_flow():
    """Test the full flow"""
    print("\n" + "="*80)
    print("TESTING FULL QDRANT FLOW")
    print("="*80)
    
    # Step 1: Load embeddings
    print("\n[STEP 1] Loading embeddings for CG2SR...")
    stdout = run_command("load_embeddings_to_qdrant.py", ["CG2SR"])
    if not stdout:
        print("[ERROR] Failed to load embeddings")
        return False
    
    # Check for success marker
    if "LOADED:50" in stdout:
        print("[✓] Loaded 50 embeddings")
    else:
        print("[ERROR] Did not load expected embeddings")
        return False
    
    # Step 2: Encode query
    print("\n[STEP 2] Encoding query...")
    query = "Qu'est-ce qu'une franchise d'assurance?"
    stdout = run_command("encode_query.py", [query])
    if not stdout:
        print("[ERROR] Failed to encode query")
        return False
    
    # Extract vector from markers
    start_marker = "[ENCODING_START]"
    end_marker = "[ENCODING_END]"
    
    start_idx = stdout.find(start_marker)
    end_idx = stdout.find(end_marker)
    
    if start_idx < 0 or end_idx <= start_idx:
        print("[ERROR] Encoding markers not found")
        return False
    
    json_str = stdout[start_idx + len(start_marker):end_idx].strip()
    
    try:
        query_vector = json.loads(json_str)
        if len(query_vector) != 1024:
            print(f"[ERROR] Vector has wrong dimension: {len(query_vector)}")
            return False
        print(f"[✓] Encoded to 1024-dim vector")
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse vector: {e}")
        return False
    
    # Step 3: Search
    print("\n[STEP 3] Searching Qdrant...")
    stdout = run_command("search_qdrant.py", [
        "CG2SR",
        json.dumps(query_vector),
        "5",
        "0.6"
    ])
    if not stdout:
        print("[ERROR] Failed to search")
        return False
    
    # Extract results from markers
    start_marker = "[RESULTS_START]"
    end_marker = "[RESULTS_END]"
    
    start_idx = stdout.find(start_marker)
    end_idx = stdout.find(end_marker)
    
    if start_idx < 0 or end_idx <= start_idx:
        print("[ERROR] Results markers not found")
        print(f"[DEBUG] Stdout: {stdout[-500:]}")
        return False
    
    json_str = stdout[start_idx + len(start_marker):end_idx].strip()
    
    try:
        results = json.loads(json_str)
        print(f"[✓] Found {len(results)} results")
        
        for i, result in enumerate(results, 1):
            print(f"\n  Result {i}:")
            print(f"    Score: {result['score']:.4f}")
            print(f"    File: {result['file_id']}, Chunk {result['chunk_index']}")
            print(f"    Text: {result['text'][:80]}...")
        
        if len(results) > 0:
            avg_score = sum(r['score'] for r in results) / len(results)
            print(f"\n[✓] Average score: {avg_score:.4f}")
            
            if avg_score >= 0.55:
                print("[✓] PASS: Average score meets threshold (0.55)")
                return True
            else:
                print(f"[✗] FAIL: Average score below threshold ({avg_score:.4f} < 0.55)")
                return False
        else:
            print("[✗] FAIL: No results found")
            return False
    
    except json.JSONDecodeError as e:
        print(f"[ERROR] Failed to parse results: {e}")
        print(f"[DEBUG] JSON string: {json_str[:200]}")
        return False


if __name__ == "__main__":
    success = test_flow()
    
    print("\n" + "="*80)
    if success:
        print("ALL TESTS PASSED ✓")
    else:
        print("TESTS FAILED ✗")
    print("="*80 + "\n")
    
    sys.exit(0 if success else 1)
