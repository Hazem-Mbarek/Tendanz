# PDF Extraction Pipeline – Improvement Plan

**Date**: December 24, 2026  
**Status**: Requirements documented, ready for implementation  
**Scope**: Structural accuracy improvements without replacing PyMuPDF4LLM

---

## Executive Summary

The current pipeline extracts text with ~97% accuracy but fails on:
1. **Table cell relationships** (numbers assigned to wrong categories)
2. **Document boundaries** (multiple logical documents merged as one)
3. **Heading hierarchy** (flat list instead of tree structure)
4. **Column reading order** (fragments still occasionally interleaved)
5. **List/paragraph segmentation** (bullets merge with text)

**Key principle**: Do not optimize character extraction at the expense of structural accuracy.

---

## Current State vs. Required State

### CG1SNR (25 pages, 4 documents)

**Current**:
- Single document classified as "statutes"
- 14 headings detected
- Insurance benefits table has incorrect cell relationships

**Required**:
- 4 separate logical documents:
  1. Insurance benefits table (page 1)
  2. GPST association statutes (pages 2–5)
  3. LINEA ALTOSANTÉ insurance conditions (pages 6–19)
  4. IMA ASSURANCES assistance convention (pages 20–25)
- Each document has correct classification and metadata
- Benefits table: AS1–AS6 columns correctly aligned with benefit rows
- Fidelity bonuses preserved as nested rows

### CG2SR (5 pages)

**Current**:
- 1 heading detected
- Two-column text occasionally interleaved
- Section hierarchy flattened

**Required**:
- Hierarchical structure:
  - Section 5 – Résiliation du contrat
    - 5.1 – Formes de la résiliation
    - 5.2 – Résiliation par l'assuré
    - 5.3 – Résiliation par l'assureur
- Two-column pages read correctly (left column → right column top-to-bottom)
- Dependent-child eligibility conditions preserved as nested list

### CG3auto (28 pages)

**Current**:
- 16 headings (flat list)
- Legal assistance fees table: 13 rows × 1 column (relationships lost)
- Depreciation table: 2 rows × 5 columns (category mapping destroyed)
- Termination tables: 3-column structure lost + heading contamination
- Glossary definitions: letter headings mixed with definitions

**Required**:
- Hierarchical structure:
  - Titre I – Objet et étendue de l'assurance
    - Article 1 – Énumération des garanties
      - 1.1 – Clause 01 – Tous déplacements/Tournées
      - 1.2 – Clause 02 – Affaires
  - Titre II – Exposé des garanties
    - Article 3 – Garantie de la responsabilité civile
  - ... (Titres III–VII + Articles 1–28)
- Legal assistance fees: 2-column structure (description | amount)
- Depreciation table: one category per row with age-based rates
- Termination tables: 3 columns without section contamination
- Glossary: letter headings separate from definitions

---

## Priority 1: Coordinate-Aware Table Reconstruction

### Why This Is P0

Incorrect table relationships produce **incorrect answers in insurance RAG**.

A table with the right numbers but wrong cell assignments is a failed extraction.

### Implementation Strategy

**Input**: Extracted text blocks with bounding boxes (x0, y0, x1, y1)

**Algorithm**:

1. **Identify table boundaries**
   - Detect repeated horizontal/vertical lines using PDF graphics operators
   - Find enclosing rectangles using block coordinate clusters
   - Support both bordered and borderless tables

2. **Identify column boundaries**
   - Collect all x-coordinates from text blocks within the table
   - Find gaps > threshold (e.g., 20pt) indicating column separators
   - Merge nearby x-values (within tolerance) into column positions
   - Validate: columns should be relatively evenly spaced

3. **Identify row boundaries**
   - Collect all y-coordinates from text blocks within the table
   - Sort and cluster blocks by y-position
   - Find gaps > threshold indicating row separators
   - Validate: row heights should be relatively consistent

4. **Assign cells**
   - For each text block, determine its row and column by coordinate proximity
   - Handle multi-line cell content (block may span multiple y-ranges)
   - Preserve empty cells (don't fill with blanks unless semantically required)
   - Mark merged cells with span information

5. **Handle special cases**
   - Merged cells: Store `rowspan` and `colspan`
   - Rotated text: Detect and normalize
   - Multi-line labels: Keep line breaks within the cell
   - Numeric alignment: Right-align numbers, left-align text (for validation)

**Output**:
```json
{
  "table": {
    "rows": 10,
    "columns": 6,
    "cells": [
      { "row": 0, "col": 0, "content": "Benefit Category", "rowspan": 1, "colspan": 1 },
      { "row": 0, "col": 1, "content": "AS1", "rowspan": 1, "colspan": 1 },
      ...
      { "row": 1, "col": 0, "content": "Medical Consultations", "rowspan": 2, "colspan": 1 },
      { "row": 1, "col": 1, "content": "100%", "rowspan": 1, "colspan": 1 },
      { "row": 2, "col": 0, "content": "", "rowspan": 0, "colspan": 0 },
      { "row": 2, "col": 1, "content": "150 €", "rowspan": 1, "colspan": 1 }
    ]
  }
}
```

### Test Cases

- **CG1SNR page 1**: Benefits table (AS1–AS6 columns × benefit rows)
- **CG3auto page 11**: Legal assistance fees (description × amount)
- **CG3auto page 19**: Depreciation rates (category × age-based rates)
- **CG3auto pages 14–15**: Termination conditions (3 columns without heading contamination)

### Acceptance Criteria

- Every cell's content matches its visual position in the PDF
- Row/column relationships preserve semantic meaning
- Empty cells are marked (not filled)
- Merged cells have correct span annotations
- No section headings appear in table rows

---

## Priority 2: Multi-Document Segmentation

### Why This Is P0

One PDF can contain multiple logical documents with different classifications and metadata.

Treating them as one document is semantically incorrect.

### Implementation Strategy

**Input**: Full extracted text with page boundaries and heading information

**Algorithm**:

1. **Identify document boundaries using**:
   - Major title changes (e.g., "TITRE I", "NEW DOCUMENT NAME")
   - Document reference numbers (e.g., "EQLOV3800M", "AC486550")
   - Changes in numbering system (e.g., from "Article" to "Clause")
   - Repeated headers/footers/branding
   - New preambles or document introductions
   - Page layout and typography changes

2. **Classify each document**:
   - Run classification on each detected logical document
   - Extract document-specific metadata (reference, date, type)
   - Assign correct page ranges

3. **Link related documents**:
   - Benefits table (page 1) should reference the associated insurance document (pages 6–19)
   - Use document titles and reference numbers to establish relationships

4. **Avoid false positives**:
   - Do not split every section into a separate document
   - Only split when clear document boundaries are present

**Output**:
```json
{
  "parent_pdf_id": "FILE_A1D155B9",
  "documents": [
    {
      "document_id": "DOC_1",
      "type": "benefits_table",
      "reference": "EQ1045A_TG_11/2023",
      "pages": [1],
      "content": "..."
    },
    {
      "document_id": "DOC_2",
      "type": "association_statutes",
      "reference": "GP001",
      "pages": [2, 3, 4, 5],
      "content": "..."
    },
    {
      "document_id": "DOC_3",
      "type": "insurance_conditions",
      "reference": "EQ1045A_NI_10/2023",
      "pages": [6, 7, ..., 19],
      "content": "..."
    }
  ]
}
```

### Test Cases

- **CG1SNR**: Split into 4 documents with correct page ranges
- **CG2SR**: Confirm as single document
- **CG3auto**: Confirm as single automobile insurance document

### Acceptance Criteria

- CG1SNR separated into 4 logical documents
- Each document has correct classification and metadata
- Page ranges are accurate
- Benefits table linked to associated insurance document

---

## Priority 3: Heading and Section Hierarchy

### Implementation Strategy

**Input**: Extracted text with font metrics and coordinates

**Algorithm**:

1. **Detect headings using**:
   - Numbering patterns:
     - `TITRE I`, `TITRE II`, etc.
     - `ARTICLE 5`, `ARTICLE 5.1`, `ARTICLE 5.2.1`
     - `Clause 01`, `Clause 02`
     - Standalone numbers: `5`, `5.1`, `5.2`
   - Font characteristics:
     - Font size > body text (e.g., 14pt+ vs 10pt)
     - Boldness (weight > 500)
     - Font family consistency
     - All-caps or Title-Case
   - Spatial characteristics:
     - Position (left margin, centered, indented)
     - Vertical spacing (gap before > gap after)
     - Separators (horizontal rules, underlines)
   - Semantic patterns:
     - Legal document keywords: "Article", "Clause", "Section", "Titre"

2. **Build hierarchy**:
   - Assign heading levels based on font size and numbering
   - `TITRE I` → level 1
   - `ARTICLE 5` → level 2 (if under a Titre)
   - `5.1` → level 3
   - `5.1.a` → level 4
   - Establish parent-child relationships by numbering precedence

3. **Assign content**:
   - Text after heading H until next heading → belongs to H
   - Avoid absorption of unrelated paragraphs or text from adjacent columns

**Output**:
```json
{
  "headings": [
    {
      "id": "h_1",
      "text": "Titre I – Objet et étendue de l'assurance",
      "level": 1,
      "numbering": "TITRE I",
      "children": [
        {
          "id": "h_1_1",
          "text": "Article 1 – Énumération des garanties",
          "level": 2,
          "numbering": "ARTICLE 1",
          "children": [
            {
              "id": "h_1_1_1",
              "text": "Clause 01 – Tous déplacements/Tournées",
              "level": 3,
              "numbering": "CLAUSE 01",
              "content": "If this usage is selected..."
            }
          ]
        }
      ]
    }
  ]
}
```

### Test Cases

- **CG2SR**: Hierarchical structure with sections 5, 5.1, 5.2, 5.3
- **CG3auto**: Hierarchical structure with Titres I–VII + Articles 1–28
- **CG1SNR**: Statutes with article hierarchy

### Acceptance Criteria

- Headings detected with correct numbering
- Hierarchical relationships preserved
- Content assigned to correct heading parent
- No heading contamination from adjacent columns

---

## Priority 4: Column-Aware Reading Order

### Implementation Strategy

**Input**: Text blocks with bounding boxes, page layout

**Algorithm**:

1. **Detect page regions**:
   - Identify text columns using x-coordinate clustering
   - Detect full-width elements (headers, tables, wide paragraphs)
   - Identify footnotes and margin notes

2. **Group blocks into columns**:
   - For each text block, determine its column by x-position
   - Handle mixed layouts (some blocks full-width, others columnar)

3. **Sort within each column**:
   - Sort blocks by y-position (top-to-bottom) within each column
   - Preserve vertical order

4. **Reconstruct paragraphs**:
   - Concatenate lines belonging to the same paragraph
   - Respect paragraph boundaries

5. **Concatenate columns**:
   - Left column → Right column (for 2-column layouts)
   - Maintain reading flow

6. **Handle special cases**:
   - Tables: Keep together, do not split across columns
   - Headers/footers: Handle separately or exclude
   - Pull quotes: Preserve formatting

**Output**: Correctly ordered text with column flow preserved

### Test Cases

- **CG2SR page 1**: Preamble and clauses in correct order
- **CG1SNR pages 2–5**: Association articles without column interleaving
- **CG3auto pages 2–3**: Glossary definitions with letter headings in correct order
- **CG3auto pages 14–15**: Table content and section headings properly separated

### Acceptance Criteria

- Two-column text reads in correct order
- No fragment interleaving
- Section headings not absorbed into adjacent column content
- Tables remain visually coherent

---

## Priority 5: Lists and Paragraph Segmentation

### Implementation Strategy

1. **Preserve bullet type and indentation**:
   - Detect bullet markers (•, -, *, etc.)
   - Preserve indentation levels
   - Maintain parent-child relationships

2. **Detect numbered lists**:
   - Identify numbering patterns (1., 1.a, i., etc.)
   - Preserve hierarchy

3. **Reconstruct paragraphs**:
   - Respect paragraph boundaries (vertical gaps, indentation changes)
   - Do not merge unrelated lines

4. **Handle word dehyphenation cautiously**:
   - Only join hyphenated words when:
     - Line break is confirmed
     - Resulting word is in a linguistic dictionary
     - Next line starts with lowercase

**Output**: Structured list and paragraph representation

### Test Cases

- **CG2SR page 1**: Dependent-child eligibility conditions as nested list
- **CG3auto page 4**: Vehicle usage clauses with nested conditions
- **CG3auto pages 2–3**: Glossary with proper definition structure

### Acceptance Criteria

- Bullet hierarchy preserved
- Numbered lists maintain order
- Paragraph boundaries respected
- No spurious word rejoinings

---

## Priority 6-8: Metadata, Validation, Footer Filtering

### P2 – Metadata Extraction

Extract and store:
- Document reference (e.g., "EQLOV3800M", "AC486550")
- Document date (e.g., "January 2023", "November 2023")
- Document type (e.g., "Automobile Insurance", "Supplementary Health Insurance")
- Issuing organization

### P2 – Automated Quality Validation

After extraction, validate:
- **Tables**: Row/column counts, numeric values in expected columns, label preservation
- **Structure**: Heading count, numbering consistency, missing articles
- **Documents**: Boundary detection, page ranges
- **Text**: Broken words, garbled characters, unexpected headers/footers

### P2 – Footer/Header Filtering

Detect and remove page numbers, repeated headers, and footers that contaminate body text.

---

## Implementation Roadmap

| Phase | Tasks | Duration | Test Files |
|-------|-------|----------|-----------|
| **Phase 1: P0** | Table reconstruction | 1-2 weeks | CG1SNR, CG3auto |
| **Phase 1: P0** | Multi-document segmentation | 1 week | CG1SNR |
| **Phase 2: P1** | Heading hierarchy | 1 week | CG2SR, CG3auto |
| **Phase 2: P1** | Column reading order | 1 week | CG2SR, CG1SNR, CG3auto |
| **Phase 2: P1** | Lists and paragraphs | 5 days | CG2SR, CG3auto |
| **Phase 3: P2** | Metadata extraction | 3 days | All |
| **Phase 3: P2** | Validation | 1 week | All |
| **Phase 3: P2** | Footer/header filtering | 3 days | All |

---

## Regression Testing Strategy

After each implementation, run against:
1. **CG1SNR** (25 pages, 4 documents, benefits table)
2. **CG2SR** (5 pages, 2-column layout, section hierarchy)
3. **CG3auto** (28 pages, complex hierarchy, multiple tables)

**Acceptance threshold**: No degradation of text extraction quality (maintain >97% preservation).

---

## Key Principles

1. **Do not replace PyMuPDF4LLM** – Use its bounding box information instead
2. **Prioritize semantic relationships** – Correct structure > perfect character count
3. **Avoid false positives** – Better to miss a structure than incorrectly detect one
4. **Support diverse layouts** – Bordered tables, borderless tables, 1-column, 2-column, mixed
5. **Test incrementally** – Implement one priority level before moving to the next

---

**Next step**: Confirm priorities, then begin Phase 1 implementation.
