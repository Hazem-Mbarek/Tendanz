import json
from pathlib import Path

# Check CG1SNR which had a TOC
with open('../pipeline_outputs/stage_2_structure/CG1SNR_stage2_structure.json', 'r', encoding='utf-8') as f:
    doc = json.load(f)

toc = doc.get('_toc', {})
print(f'CG1SNR TOC:')
print(f'  Has TOC: {toc.get("has_toc")}')
print(f'  Entries: {len(toc.get("entries", []))}')
if toc.get('entries'):
    print(f'  First 5 entries:')
    for entry in toc.get('entries', [])[:5]:
        print(f'    {entry["number"]}: {entry["text"][:40]}')

chapters = doc.get('_chapters', [])
print(f'\n  Detected chapters: {len(chapters)}')
print(f'  First 5:')
for text, page in chapters[:5]:
    print(f'    p.{page}: {text[:40]}')
