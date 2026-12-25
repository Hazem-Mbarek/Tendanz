# PDF Extraction Pipeline – Next Phase Overview

**Phase Completed**: Multi-column fix (reading order correction)  
**Phase Starting**: Structural accuracy improvements (table, hierarchy, boundaries)

---

## Why This Matters

The current pipeline extracts text with **~97% character accuracy**, but fails on **semantic relationships**:

- A table with the right numbers in the wrong cells is a failed extraction
- Multiple documents merged as one is semantically incorrect
- Flat heading lists make hierarchical documents unsearchable
- Two-column fragments still occasionally interleave

**For insurance RAG systems**, structural accuracy matters more than character count.

---

## What We're Fixing (Prioritized)

### Phase 1: Critical (P0) – 2-3 weeks
1. **Tables**: Coordinate-aware cell reconstruction
   - Fix: CG1SNR benefits table (AS1–AS6 alignment)
   - Fix: CG3auto legal fees (description ↔ amount)
   - Fix: CG3auto depreciation (category ↔ rates)

2. **Document Boundaries**: Multi-document segmentation
   - Fix: CG1SNR → split into 4 logical documents
   - Each document: separate classification + metadata

### Phase 2: Important (P1) – 3-4 weeks
3. **Hierarchy**: Heading and section structure
   - Fix: Flat 16 headings → hierarchical tree
   - Support: Titre → Article → Clause nesting

4. **Reading Order**: Column-aware reconstruction
   - Fix: Occasional column interleaving
   - Respect: Table/heading boundaries

5. **Lists**: Paragraph and list segmentation
   - Fix: Bullets merging into paragraphs
   - Preserve: Nesting and indentation

### Phase 3: Supporting (P2) – 2-3 weeks
6. **Metadata**: Reference and date extraction
7. **Validation**: Automated quality checks
8. **Filtering**: Footer/header removal

---

## Implementation Approach

**Key Principle**: Do not replace PyMuPDF4LLM – **enhance it with coordinate analysis**

### Process

```
1. Existing text extraction (PyMuPDF4LLM)
        ↓
2. NEW: Analyze bounding boxes (coordinates)
        ↓
3. NEW: Reconstruct structure (tables, hierarchy, boundaries)
        ↓
4. Existing classification/detection (runs on reconstructed text)
        ↓
5. Output: Structured JSON with semantic relationships preserved
```

### Technology

- **Input**: Text blocks with bounding boxes (x0, y0, x1, y1)
- **Analysis**: Coordinate clustering, gap detection, pattern matching
- **Output**: Structured JSON (cells, hierarchy, boundaries)
- **Language**: Python (extend existing pipeline)

---

## Acceptance Criteria

1. ✓ CG1SNR benefits table: Every cell value matches its visual position
2. ✓ CG1SNR separated: 4 documents with correct page ranges and metadata
3. ✓ CG3auto tables: Depreciation categories align with rates
4. ✓ CG3auto hierarchy: Titres I–VII + Articles 1–28 in tree structure
5. ✓ CG2SR hierarchy: Sections 5 → 5.1 → 5.2 → 5.3 preserved
6. ✓ Two-column pages: Read in correct order without interleaving
7. ✓ Lists: Bullets and nesting preserved
8. ✓ Metadata: References like "EQLOV3800M" extracted when present
9. ✓ No regression: Text extraction quality stays >97%

---

## Risk Mitigation

**Risks**:
- Coordinate-based reconstruction could introduce new errors
- Complex table layouts may require special handling
- Heading detection patterns may have false positives

**Mitigation**:
- Test incrementally (one priority level at a time)
- Run regression tests after each change
- Support diverse layouts (bordered, borderless, mixed)
- Avoid false positives (better to miss than incorrectly detect)

---

## Documentation Created

| Document | Purpose |
|----------|---------|
| `EXTRACTION_IMPROVEMENTS_PLAN.md` | Detailed implementation roadmap with algorithms |
| `CURRENT_VS_REQUIRED_STATE.md` | Before/after examples showing required improvements |
| `QUICK_TEST_SUMMARY.md` | Test results from Phase 1 (column-fixer) |
| `PIPELINE_FULL_RUN_RESULTS.md` | Complete test results (all 5 PDFs) |
| `PDF_EXTRACTION_PIPELINE_IMPLEMENTATION.md` | Main implementation summary |

---

## Timeline

| Phase | Priority | Duration | Start |
|-------|----------|----------|-------|
| Phase 1 | P0 (Critical) | 2–3 weeks | Immediate |
| Phase 2 | P1 (Important) | 3–4 weeks | After Phase 1 |
| Phase 3 | P2 (Supporting) | 2–3 weeks | After Phase 2 |
| **Total** | **–** | **~8–10 weeks** | **–** |

---

## Success Metric

**Before**: 97% character accuracy, 20% semantic accuracy  
**After**: 97% character accuracy, **95%+ semantic accuracy**

Semantic accuracy = percentage of extracted cells/headings/documents that match visual PDF.

---

## Next Steps

1. ✓ Confirm priorities (table reconstruction → document segmentation → hierarchy)
2. ✓ Read detailed algorithms in `EXTRACTION_IMPROVEMENTS_PLAN.md`
3. Create Python module: `coordinate_table_extractor.py`
4. Implement table reconstruction (Phase 1a)
5. Test on CG1SNR page 1 (benefits table)
6. Extend to CG3auto tables
7. Implement document segmentation (Phase 1b)
8. Test on CG1SNR (4-document split)
9. Begin Phase 2 (hierarchy)

---

**Status**: Planning complete, ready for implementation  
**Owners**: Python backend team (table/hierarchy logic) + QA (regression testing)  
**Stakeholders**: RAG system depends on semantic accuracy
