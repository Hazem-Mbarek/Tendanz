# Pipeline Organization & Usage

## Structure

```
pipeline/
├── 2_extraction/outputs/      # Extracted text & structure (stage 2 JSON)
├── 3_hierarchy/outputs/       # Filtered + hierarchical 
├── 6_chunks/outputs/          # Final JSONL chunks ← indexed here
├── orchestrate.py             # Unified pipeline runner
└── results.json               # Last run results
```

## Saved Outputs Only

**Extraction** (Stage 2): `{stem}_stage2_structure.json` - Extracted text with hierarchical structure  
**Hierarchy** (Stage 3): `{stem}_filtered.json` - Filtered elements with heading hierarchy  
**Chunks** (Stage 6): `{stem}.jsonl` - Final chunks (480-token max, ready for indexing)  

## Running the Pipeline

### Full Pipeline (All 4 PDFs)

```bash
python pipeline/orchestrate.py data/knowledge/files/CG1SNR.pdf pipeline
python pipeline/orchestrate.py data/knowledge/files/CG2SR.pdf pipeline
python pipeline/orchestrate.py data/knowledge/files/CG3auto.pdf pipeline
python pipeline/orchestrate.py data/knowledge/files/CG4MRH.pdf pipeline
```

### Single PDF

```bash
python pipeline/orchestrate.py data/knowledge/files/CG1SNR.pdf pipeline
```

## Output Files

### Stage 2 Extraction: `pipeline/2_extraction/outputs/{stem}_stage2_structure.json`

Extracted text with hierarchical structure:
```json
{
  "doc_id": "hash...",
  "source_file": "CG1SNR.pdf",
  "product": "santé SNR",
  "total_pages": 25,
  "elements": [
    {
      "elem_id": "elem_0",
      "type": "heading|text|table",
      "text": "...",
      "page": 1,
      "table_cells": [...]
    }
  ]
}
```

### Stage 3 Hierarchy: `pipeline/3_hierarchy/outputs/{stem}_filtered.json`

Filtered elements with heading hierarchy:
```json
{
  "elements": [...],
  "hierarchy": {
    "headings": [...],
    "outline": [...]
  }
}
```

### Stage 6 Final Output: `pipeline/6_chunks/outputs/{stem}.jsonl`

JSONL format (one chunk per line):
```json
{
  "chunk_id": "a1b2c3d4...",
  "doc_id": "hash...",
  "source_file": "CG1SNR.pdf",
  "product": "santé SNR",
  "title_path": ["Section", "Subsection"],
  "text": "Full chunk text with context...",
  "page_start": 1,
  "page_end": 2,
  "elem_ids": ["elem_0", "elem_1", ...],
  "token_count": 285,
  "tokenizer_model": "BAAI/bge-m3",
  "chunker_version": "0.2"
}
```

### Results: `pipeline/results.json`

```json
{
  "timestamp": "2026-12-28T01:35:00.000000",
  "pdf": "CG1SNR",
  "stages": {
    "0": {"name": "Input", "status": "success"},
    "1": {"name": "Validation", "status": "success", "result": {...}},
    "2": {"name": "Extraction→Finalization", "status": "success", "result": {...}}
  }
}
```

## Final Statistics

| PDF | Chunks | Median | Avg | <100 | >480 |
|-----|--------|--------|-----|------|------|
| CG1SNR | 139 | 285 | 282 | 2 | 0 |
| CG2SR | 50 | 238 | 232 | 2 | 0 |
| CG3auto | 158 | 254 | 251 | 12 | 0 |
| CG4MRH | 399 | 234 | 231 | 60 | 0 |
| **TOTAL** | **746** | **~253** | **~249** | **76** | **0** |

## Quality Checks

✅ All chunks ≤ 480 tokens  
✅ No chunks > 480 tokens  
✅ Median token count ~250 (balanced)  
✅ Title paths preserved  
✅ Element IDs tracked  
✅ Page ranges accurate
