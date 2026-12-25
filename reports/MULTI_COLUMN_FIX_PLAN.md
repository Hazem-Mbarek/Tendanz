# Multi-Column PDF Extraction Fix Plan

**Status**: Design Phase → Implementation  
**Priority**: High (Critical for insurance document accuracy)  
**Issue**: PyMuPDF4LLM incorrectly handles multi-column layouts, breaking reading order

---

## 🎯 Problem Statement

Insurance PDFs like CG4MRH contain multi-column layouts where PyMuPDF4LLM produces:
- Broken words at column boundaries: `Introdu|ction`
- Mixed left/right column content on same line
- Table artifacts (pipes) obscuring actual content
- **Wrong reading order**: Exclusions appear before Guarantees

**Example of incorrect extraction:**
```
1. Garantie vol
2. Exclusions générales
3. Nous garantissons...
4. Ne sont pas couverts...
5. Les dommages...
```

**Expected correct extraction:**
```
1. Garantie vol
2. Nous garantissons...
3. Les dommages...
4. Exclusions générales
5. Ne sont pas couverts...
```

---

## ✅ Core Strategy (Region-First, Column-Wise)

### 1. Layout Analysis
Classify text blocks into regions:
- **Single-column**: Normal text flow, < 50pt horizontal gap
- **Multi-column**: Persistent gap > 50pt across multiple lines
- **Table regions**: Preserve aligned cells, don't treat as columns
- **Full-width**: Headings, section breaks (keep in original position)

### 2. Column Detection (Multi-Column Regions Only)
- Find persistent gaps in X-coordinates across multiple rows
- Verify gap persists (not a single-line anomaly)
- Define column boundaries relative to page width
- Do NOT apply to tables (different semantics)

### 3. Text Reconstruction by Region
- **Single-column regions**: Preserve original Y-ordering
- **Multi-column regions**: 
  1. Sort within each column by Y-position
  2. Concatenate left column, then right column (complete sections)
  3. NOT global Y-sorting (avoids interleaving)
- **Table regions**: Preserve table structure as-is
- **Full-width regions**: Keep in original position

### 4. Split-Word Repair
Only merge adjacent text segments when:
- Bounding boxes are adjacent (no gap)
- Text indicates continuation (heuristic: `Intro|duction` → `Introduction`)
- NOT at table boundaries
- Verified, not aggressive

### 5. Preserve Both Versions
Store both in output:
- `raw_text`: Original PyMuPDF4LLM extraction (unchanged)
- `reconstructed_text`: Column-fixed version
- Enables regression detection and manual verification

---

## 🛠️ Implementation Architecture

### New Module: `column_fixer.py`

```
Input: PyMuPDF text blocks with bounding boxes
  │
  ├─ Step 1: Analyze layout
  │   ├─ Classify regions (single-col, multi-col, table, full-width)
  │   └─ Identify boundaries
  │
  ├─ Step 2: Detect columns (multi-column regions only)
  │   ├─ Find persistent X-gaps
  │   ├─ Verify across multiple lines
  │   └─ Define column boundaries
  │
  ├─ Step 3: Reconstruct reading order
  │   ├─ Sort within each region
  │   ├─ Sort within each column by Y
  │   ├─ Concatenate columns (left → right)
  │   └─ Preserve table and full-width regions
  │
  ├─ Step 4: Repair split words
  │   ├─ Detect adjacent text at boundaries
  │   ├─ Verify split (heuristic)
  │   └─ Rejoin only when confident
  │
  └─ Output: Reconstructed text + metadata

Output:
  ├─ reconstructed_text: Correctly ordered text
  ├─ regions: Identified regions (for debugging)
  ├─ columns: Detected columns (for debugging)
  └─ changes: List of modifications made (for verification)
```

### Integration in Pipeline

```
PDF Input
    ↓
PyMuPDF text extraction with bboxes
    ↓
Column Fixer (NEW STEP)
    ├─ raw_text (original)
    └─ reconstructed_text (fixed)
    ↓
Classification (uses reconstructed_text)
    ↓
Structure Detection
    ↓
Table Extraction
    ↓
JSON Output
    ├─ raw_text (original PyMuPDF4LLM output)
    ├─ reconstructed_text (column-fixed)
    ├─ classification (on reconstructed)
    └─ ... rest of extraction
```

---

## 📋 Implementation Tasks

### Phase 1: Core Detection
- [ ] Extract text blocks with bounding boxes from PDF using PyMuPDF
- [ ] Analyze X-coordinates to detect persistent column gaps
- [ ] Classify page regions (single-column, multi-column, table, full-width)
- [ ] Verify column boundaries are consistent across multiple lines

### Phase 2: Text Reconstruction
- [ ] Implement region-aware sorting
- [ ] Sort within single-column regions by Y-position
- [ ] Sort within multi-column regions: each column by Y, then left→right
- [ ] Preserve table regions without reordering
- [ ] Keep full-width regions in original position

### Phase 3: Word Repair & Cleanup
- [ ] Detect split words at column boundaries
- [ ] Implement heuristic verification (adjacent boxes, text continuation)
- [ ] Rejoin verified splits only
- [ ] Remove table pipes and formatting artifacts (carefully)

### Phase 4: Testing & Validation
- [ ] Test CG4MRH pages 0-3 (multi-column): Verify correct ordering
- [ ] Test CG4MRH page 4 (single-column): Verify no regression
- [ ] Test section order: Garantie before Exclusions
- [ ] Test split words: No artificial spaces, all text preserved
- [ ] Test tables: No missing or duplicated cells
- [ ] Compare raw vs reconstructed: Measure differences

### Phase 5: Integration
- [ ] Add column_fixer to pipeline (after text extraction, before classification)
- [ ] Update classification to use reconstructed_text
- [ ] Store both raw_text and reconstructed_text in JSON output
- [ ] Add metadata about regions and changes to output

### Phase 6: Documentation
- [ ] Update pipeline report with column-fix results
- [ ] Document limitations and edge cases
- [ ] Add testing results showing before/after

---

## 🧪 Measurable Test Cases

| Test | Expected Result | Pass Criteria |
|------|-----------------|---------------|
| CG4MRH pages 0-3 | Correct multi-column reading order | Garantie appears before Exclusions in correct positions |
| CG4MRH page 4 | No regression on single-column | Text identical to original |
| Garantie/Dommages/Exclusions | Sections in expected sequence | Sections ordered top-to-bottom, left column first |
| Split words | Correctly rejoined | `Introduction` not `Intro duction`, character count preserved |
| Tables | No data loss | All cells present, no duplicates |
| Page boundaries | Text stays with correct page | No text migrates between pages |
| Classification | Correct on reconstructed text | Classification accuracy maintained or improved |
| Diff comparison | Minimal true changes | Verify no silent data loss (compare line counts) |

---

## ⚠️ Implementation Constraints

### Keep Scope Narrow
- ✅ ONLY: Reconstruct reading order from PDF geometry
- ❌ NOT: General document cleaner
- ❌ NOT: OCR corrector
- ❌ NOT: Text normalizer

### Design Principles
- **Preserve tables**: Do not treat table columns as text columns
- **Preserve originals**: Store raw_text unchanged
- **Verify changes**: Only split-word repairs that are verified
- **Region-aware**: Sort within regions, not globally
- **Reversible**: Changes are traceable and comparable

### Error Handling
- If column detection fails: Fall back to original text
- If region analysis uncertain: Use original order
- If split-word verification fails: Keep separate
- Never silently drop text
- Always log what changed

---

## 📊 Success Metrics

**Objective**: Reconstruct multi-column insurance PDFs with correct reading order

| Metric | Current | Target |
|--------|---------|--------|
| Multi-column pages | ❌ Broken order | ✅ Correct order |
| Split words | ❌ Present (Intro\|duction) | ✅ Repaired |
| Table preservation | ❌ Treated as columns | ✅ Preserved |
| Single-column regression | N/A | ✅ Zero regression |
| Text loss | N/A | ✅ Zero loss |
| Classification accuracy | Medium | ✅ Improved |

---

## 🔄 Revision History

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2026-12-24 | Initial region-first design after user feedback |

---

## 📝 Notes

This plan was refined based on feedback identifying the flaw in global Y-position sorting. The key insight: **region-first, column-wise ordering** (not global Y-sorting) is essential for preserving document semantics.

The implementation should remain focused and narrow—a single-responsibility module that reconstructs reading order. Other concerns (table handling, OCR correction, classification) are handled by separate components in the pipeline.

**Next Step**: Implement Phase 1 (Core Detection) in `column_fixer.py`
