"""Print statistics about final chunks."""

import json
from pathlib import Path
from typing import Dict, List


def analyze_chunks(output_dir: Path):
    """Analyze and print chunk statistics."""
    output_files = sorted(output_dir.glob('*.jsonl'))
    
    total_chunks = 0
    all_tokens = []
    
    print(f"\n{'='*80}")
    print("CHUNK STATISTICS")
    print(f"{'='*80}\n")
    
    for output_file in output_files:
        chunks = []
        with open(output_file, 'r', encoding='utf-8') as f:
            for line in f:
                if line.strip():
                    chunks.append(json.loads(line))
        
        if not chunks:
            continue
        
        token_counts = [c.get('token_count', 0) for c in chunks]
        all_tokens.extend(token_counts)
        total_chunks += len(chunks)
        
        # Calculate stats
        min_tokens = min(token_counts)
        max_tokens = max(token_counts)
        avg_tokens = sum(token_counts) / len(token_counts)
        
        # Median
        sorted_tokens = sorted(token_counts)
        if len(sorted_tokens) % 2 == 0:
            median = (sorted_tokens[len(sorted_tokens)//2 - 1] + sorted_tokens[len(sorted_tokens)//2]) / 2
        else:
            median = sorted_tokens[len(sorted_tokens)//2]
        
        under_100 = len([t for t in token_counts if t < 100])
        over_480 = len([t for t in token_counts if t > 480])
        
        print(f"{output_file.name}")
        print(f"  Chunks: {len(chunks)}")
        print(f"  Median tokens: {median:.0f}")
        print(f"  Avg tokens: {avg_tokens:.0f}")
        print(f"  Min: {min_tokens}, Max: {max_tokens}")
        print(f"  Under 100 tokens: {under_100}")
        print(f"  Over 480 tokens: {over_480}")
        print()
    
    # Overall stats
    if all_tokens:
        sorted_tokens = sorted(all_tokens)
        if len(sorted_tokens) % 2 == 0:
            median = (sorted_tokens[len(sorted_tokens)//2 - 1] + sorted_tokens[len(sorted_tokens)//2]) / 2
        else:
            median = sorted_tokens[len(sorted_tokens)//2]
        
        avg_tokens = sum(all_tokens) / len(all_tokens)
        under_100 = len([t for t in all_tokens if t < 100])
        over_480 = len([t for t in all_tokens if t > 480])
        
        print(f"{'='*80}")
        print("TOTAL")
        print(f"{'='*80}")
        print(f"Total chunks: {total_chunks}")
        print(f"Median tokens: {median:.0f}")
        print(f"Avg tokens: {avg_tokens:.0f}")
        print(f"Under 100 tokens: {under_100}")
        print(f"Over 480 tokens: {over_480}")
        print()


if __name__ == '__main__':
    output_dir = Path('data/chunks')
    analyze_chunks(output_dir)
