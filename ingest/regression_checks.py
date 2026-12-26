"""
Regression checks for CG3auto.pdf chunks.
"""

import json
from pathlib import Path

DOC_ID = "1619969a61a41e4da0fde0c9aff252f9e470370ca05b5ebf57f578ab0ad2bf5f"
chunks_file = Path(f"../data/chunks/{DOC_ID}_chunks.jsonl")

if not chunks_file.exists():
    print(f"Chunks file not found: {chunks_file}")
    exit(1)

# Load chunks
chunks = []
with open(chunks_file, encoding="utf-8") as f:
    for line in f:
        chunks.append(json.loads(line))

print("=" * 70)
print("REGRESSION CHECKS FOR CG3AUTO.PDF")
print("=" * 70)
print()

# CHECK 1: Cession du véhicule + 10 jours in same chunk
print("[CHECK 1] Cession du véhicule + 10 jours in same chunk (page 14)")
print("-" * 70)

cession_chunk = None
for chunk in chunks:
    text = chunk.get("text", "").lower()
    page = chunk.get("page_start", 0)
    # Look for page 14 specifically (or nearby)
    if page >= 13 and page <= 15:
        if "cession" in text and "10 jours" in text:
            cession_chunk = chunk
            break

if not cession_chunk:
    # Fallback: find any chunk with both
    for chunk in chunks:
        text = chunk.get("text", "").lower()
        if "cession" in text and "10 jours" in text:
            cession_chunk = chunk
            break

if cession_chunk:
    print("PASS: Both terms in same chunk")
    print(f"  Breadcrumb: {cession_chunk.get('breadcrumb')[:70]}")
    print(f"  Page: {cession_chunk.get('page_start')}")
    print(f"  Tokens: {cession_chunk.get('token_count')}")
else:
    print("FAIL: Terms not in same chunk")
print()

# CHECK 2: Page range
print("[CHECK 2] Page range (should be 1-28 or 2-28)")
print("-" * 70)

pages = set(c.get("page_start") for c in chunks)
if pages:
    min_page = min(pages)
    max_page = max(pages)
    print(f"Page range: {min_page} to {max_page}")
    
    if max_page == 28:
        print("PASS: Highest page is 28")
    else:
        print(f"WARNING: Highest page is {max_page}, expected 28")
else:
    print("FAIL: No page information in chunks")
print()

# CHECK 3: Glossary terms (each should have one term)
print("[CHECK 3] Glossary terms")
print("-" * 70)

glossary_chunks = [c for c in chunks if c.get("type") == "definition"]
print(f"Total glossary chunks: {len(glossary_chunks)}")

# Each glossary chunk should have a term field or unique content
glossary_terms = set()
for c in glossary_chunks:
    term = c.get("term")
    if term:
        glossary_terms.add(term)
    else:
        # Extract from breadcrumb (last part)
        breadcrumb = c.get("breadcrumb", "")
        if ">" in breadcrumb:
            last_part = breadcrumb.split(">")[-1].strip()
            if last_part and last_part != "Glossaire":
                glossary_terms.add(last_part)

print(f"Unique glossary terms: {len(glossary_terms)}")

if glossary_terms:
    print("Sample terms:")
    for term in sorted(glossary_terms)[:5]:
        print(f"  - {term}")
else:
    print("WARNING: No glossary terms extracted")
print()

# CHECK 4: Table chunks
print("[CHECK 4] Table chunks")
print("-" * 70)

table_chunks = [c for c in chunks if c.get("type") == "table"]
print(f"Total table chunks: {len(table_chunks)}")

if table_chunks:
    print("Sample tables:")
    for chunk in table_chunks[:3]:
        print(f"  - {chunk.get('breadcrumb')[:60]}")
        print(f"    Page: {chunk.get('page_start')}, Tokens: {chunk.get('token_count')}")
else:
    print("WARNING: No table chunks found")
print()

# CHECK 5: Max token count
print("[CHECK 5] Token counts")
print("-" * 70)

tokens = sorted([c.get("token_count", 0) for c in chunks])
max_tokens = max(tokens)
over_800 = len([t for t in tokens if t > 800])

print(f"Max tokens: {max_tokens}")
print(f"Chunks > 800: {over_800}")

if max_tokens <= 800:
    print("PASS: All chunks <= 800 tokens")
elif over_800 <= 1:
    print(f"WARNING: {over_800} chunk(s) over 800 tokens")
else:
    print(f"FAIL: {over_800} chunks over 800 tokens")
print()

# CHECK 6: Chunk types
print("[CHECK 6] Chunk types distribution")
print("-" * 70)

types = {}
for c in chunks:
    t = c.get("type", "unknown")
    types[t] = types.get(t, 0) + 1

for t, count in sorted(types.items()):
    print(f"  {t}: {count}")
print()

# CHECK 7: Breadcrumb uniqueness
print("[CHECK 7] Breadcrumb uniqueness (no two neighbors should share breadcrumb)")
print("-" * 70)

duplicates = 0
prev_breadcrumb = None
for chunk in chunks:
    breadcrumb = chunk.get("breadcrumb")
    if breadcrumb == prev_breadcrumb:
        duplicates += 1
        print(f"  Duplicate: {breadcrumb[:60]}")
    prev_breadcrumb = breadcrumb

if duplicates == 0:
    print("PASS: No adjacent chunks share breadcrumb")
else:
    print(f"FAIL: {duplicates} adjacent chunks share breadcrumb")
print()

print("=" * 70)
print("SUMMARY")
print("=" * 70)
print(f"Total chunks: {len(chunks)}")
print(f"Token range: {min(tokens)}-{max(tokens)}")
print(f"Pages: {min(pages)}-{max(pages)}")
print(f"Types: {', '.join(f'{t}({c})' for t, c in sorted(types.items()))}")
