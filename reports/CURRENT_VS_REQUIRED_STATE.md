# PDF Extraction Pipeline – Current vs. Required State

---

## Document 1: CG1SNR (25 pages)

### Current State

```
{
  "document_id": "DOC_310216A5",
  "document_type": "statutes",
  "pages": [1-25],
  "headings": 14,
  "sections": 2,
  "tables": 3,
  "issues": [
    "All 4 logical documents merged into one",
    "Benefits table (page 1): AS1-AS6 columns broken",
    "No document boundaries detected",
    "No metadata references extracted"
  ]
}
```

### Required State

```
{
  "parent_pdf_id": "FILE_...",
  "documents": [
    {
      "document_id": "DOC_1_BENEFITS",
      "type": "benefits_table",
      "reference": "EQ1045A_TG_11/2023",
      "date": "November 2023",
      "pages": [1],
      "tables": [
        {
          "name": "Insurance Benefits - Comparison",
          "rows": 15,
          "columns": 7,
          "content": {
            "headers": ["Benefit Category", "AS1", "AS2", "AS3", "AS4", "AS5", "AS6"],
            "rows": [
              ["Medical Consultations", "100%", "100%", "80%", "80%", "50%", "50%"],
              ["OPTAM Conditions", "Yes", "Yes", "Yes", "Yes", "No", "No"],
              ["Reimbursement", "150€", "150€", "120€", "120€", "75€", "75€"],
              ["Fidelity Bonus", {"year1": "10%", "year2": "15%", "year3": "20%"}, ...]
            ]
          }
        }
      ]
    },
    {
      "document_id": "DOC_2_GPST",
      "type": "association_statutes",
      "reference": "GP001",
      "pages": [2, 3, 4, 5],
      "headings": {
        "level": 1,
        "title": "GPST Association Statutes",
        "children": [
          {
            "level": 2,
            "title": "Article 1 - Constitution",
            "content": "..."
          }
        ]
      }
    },
    {
      "document_id": "DOC_3_LINEA",
      "type": "insurance_conditions",
      "reference": "EQ1045A_NI_10/2023",
      "date": "October 2023",
      "pages": [6, 7, ..., 19],
      "classification": "legal_contract, general_conditions",
      "headings": {
        "level": 1,
        "title": "LINEA ALTOSANTÉ - Conditions Générales",
        "children": [
          {
            "level": 2,
            "title": "Article 1 - Coverage Scope",
            "children": [
              {
                "level": 3,
                "title": "1.1 - Covered Services"
              }
            ]
          }
        ]
      }
    },
    {
      "document_id": "DOC_4_IMA",
      "type": "assistance_convention",
      "reference": "20220421-0000004101",
      "pages": [20, 21, ..., 25],
      "classification": "legal_contract, assistance"
    }
  ]
}
```

**Improvements**: 
✓ 4 documents separated with correct page ranges  
✓ Each document classified independently  
✓ Document metadata (reference, date) extracted  
✓ Benefits table structure preserved (AS1–AS6 × benefit rows)  
✓ Fidelity bonuses preserved as nested structure

---

## Document 2: CG2SR (5 pages)

### Current State

**Text extraction** (mostly correct):
```
Preamble text from left column...
Clause text from right column mixed in...
Section 5 – Résiliation du contrat
  Subsections 5.1, 5.2, 5.3 appear as headings but no hierarchy
Dependent-child eligibility conditions appear as plain text
```

**Structure**:
```json
{
  "headings": [1],
  "sections": [1],
  "hierarchy": "flat"
}
```

### Required State

**Hierarchy**:
```json
{
  "headings": [
    {
      "id": "h_1",
      "level": 1,
      "text": "5 – Résiliation du contrat",
      "numbering": "5",
      "children": [
        {
          "id": "h_1_1",
          "level": 2,
          "text": "5.1 – Formes de la résiliation",
          "numbering": "5.1",
          "content": "..."
        },
        {
          "id": "h_1_2",
          "level": 2,
          "text": "5.2 – Résiliation par l'assuré",
          "numbering": "5.2",
          "children": [
            {
              "id": "h_1_2_1",
              "level": 3,
              "text": "5.2.1 – Notice requirements",
              "content": "..."
            }
          ]
        },
        {
          "id": "h_1_3",
          "level": 2,
          "text": "5.3 – Résiliation par l'assureur",
          "numbering": "5.3",
          "content": "..."
        }
      ]
    }
  ]
}
```

**Lists**:
```json
{
  "dependent_child_eligibility": {
    "type": "nested_list",
    "content": [
      {
        "bullet": "•",
        "text": "Child must be under 25 years old",
        "children": [
          {
            "bullet": "◦",
            "text": "Exception: Full-time students until age 28"
          }
        ]
      },
      {
        "bullet": "•",
        "text": "Financially dependent on subscriber"
      }
    ]
  }
}
```

**Reading order** (confirmed correct):
```
Left column (top to bottom):
  Preamble text...
Right column (top to bottom):
  Clause text...
(NOT interleaved)
```

**Improvements**:
✓ Hierarchical section structure (5 → 5.1 → 5.2 → 5.3)  
✓ Lists preserve nesting and bullet types  
✓ Two-column reading order correct  
✓ Eligibility conditions as structured list, not plain text

---

## Document 3: CG3auto (28 pages)

### Current State

**Example A: Legal Assistance Fees Table (Page 11)**

Currently extracted as: 13 rows × 1 column

```
Row 1:  "Réunion d'expertise 400 €"
Row 2:  "Intervention amiable 150 €"
Row 3:  "Autres interventions 200 €"
Row 4:  "Référé ou requête 500 €"
Row 5:  "Tribunal Correctionnel 650 €"
...
```

**Problem**: Description and amount in same cell, relationship unclear

**Example B: Depreciation Table (Page 19)**

Currently extracted as: 2 rows × 5 columns

```
Row 1: "Autoradio, Clothing, Sports equipment, Cameras | 1 year: 25% | 2 years: 40% | ..."
Row 2: "Leather goods, Glasses, Other objects | 1 year: 30% | 2 years: 50% | ..."
```

**Problem**: Multiple categories crammed into single cells, rate mapping destroyed

**Example C: Termination Tables (Pages 14–15)**

Currently extracted as 3 columns but contaminated by next section:

```
Row N:  "Article text | Circumstances | Timeline"
Row N+1: "Titre V - Obligations du Souscripteur" [CONTAMINATION]
```

**Problem**: Section heading bleeding into table

**Example D: Glossary (Pages 2–3)**

Currently extracted as: glossary entries mixed with letter headings

```
"A
Accident: an event causing damage to property...
Acte: legal document...
B
Bénéficiaire: person entitled to coverage..."
```

**Problem**: Letter headings ("A", "B") not separated from definitions

**Heading detection**:
```json
{
  "headings": 16,
  "hierarchy": "flat",
  "issues": [
    "Titre I, II, III... extracted but not hierarchized",
    "Articles 1-28 appear as level-1 headings",
    "Clauses 01-02 not distinguished from articles",
    "Nested subsections missing"
  ]
}
```

### Required State

**Example A: Legal Assistance Fees (Page 11)**

```json
{
  "table": {
    "name": "Legal Assistance Fees",
    "rows": 5,
    "columns": 2,
    "cells": [
      { "row": 0, "col": 0, "content": "Description", "header": true },
      { "row": 0, "col": 1, "content": "Amount", "header": true },
      { "row": 1, "col": 0, "content": "Réunion d'expertise" },
      { "row": 1, "col": 1, "content": "400 €" },
      { "row": 2, "col": 0, "content": "Intervention amiable" },
      { "row": 2, "col": 1, "content": "150 €" },
      { "row": 3, "col": 0, "content": "Autres interventions" },
      { "row": 3, "col": 1, "content": "200 €" },
      { "row": 4, "col": 0, "content": "Référé ou requête" },
      { "row": 4, "col": 1, "content": "500 €" },
      { "row": 5, "col": 0, "content": "Tribunal Correctionnel" },
      { "row": 5, "col": 1, "content": "650 €" }
    ]
  }
}
```

**Improvements**: Description and amount in separate columns, relationship clear

**Example B: Depreciation Table (Page 19)**

```json
{
  "table": {
    "name": "Object Depreciation Rates",
    "rows": 7,
    "columns": 5,
    "cells": [
      { "row": 0, "col": 0, "content": "Object Category", "header": true },
      { "row": 0, "col": 1, "content": "1 year", "header": true },
      { "row": 0, "col": 2, "content": "2 years", "header": true },
      { "row": 0, "col": 3, "content": "3 years", "header": true },
      { "row": 0, "col": 4, "content": "4+ years", "header": true },
      { "row": 1, "col": 0, "content": "Autoradio and Electronic Equipment" },
      { "row": 1, "col": 1, "content": "25%" },
      { "row": 1, "col": 2, "content": "40%" },
      { "row": 1, "col": 3, "content": "55%" },
      { "row": 1, "col": 4, "content": "70%" },
      { "row": 2, "col": 0, "content": "Clothing" },
      { "row": 2, "col": 1, "content": "30%" },
      { "row": 2, "col": 2, "content": "50%" },
      { "row": 2, "col": 3, "content": "65%" },
      { "row": 2, "col": 4, "content": "80%" },
      ...
    ]
  }
}
```

**Improvements**: Each category in its own row, rates aligned correctly

**Example C: Termination Tables (Pages 14–15)**

```json
{
  "table": {
    "name": "Contract Termination Provisions",
    "boundary": { "top": 450, "left": 50, "right": 550, "bottom": 650 },
    "rows": 4,
    "columns": 3,
    "cells": [
      { "row": 0, "col": 0, "content": "Qui peut résilier ?", "header": true },
      { "row": 0, "col": 1, "content": "Les circonstances", "header": true },
      { "row": 0, "col": 2, "content": "Les délais de préavis", "header": true },
      { "row": 1, "col": 0, "content": "L'assuré" },
      { "row": 1, "col": 1, "content": "À tout moment" },
      { "row": 1, "col": 2, "content": "Sans préavis" },
      ...
    ]
  },
  "next_section_start": 700,
  "contamination_check": "PASS: No section heading in table cells"
}
```

**Improvements**: Table boundaries respected, section heading excluded

**Example D: Glossary (Pages 2–3)**

```json
{
  "glossary": {
    "letter_a": {
      "letter_heading": "A",
      "entries": [
        {
          "term": "Accident",
          "definition": "An event causing damage to property or bodily injury..."
        },
        {
          "term": "Acte",
          "definition": "A legal document establishing rights or obligations..."
        }
      ]
    },
    "letter_b": {
      "letter_heading": "B",
      "entries": [
        {
          "term": "Bénéficiaire",
          "definition": "A person entitled to receive coverage benefits..."
        }
      ]
    }
  }
}
```

**Improvements**: Letter headings separated from definitions, structure preserved

**Heading hierarchy**:

```json
{
  "headings": [
    {
      "id": "h_titre_1",
      "level": 1,
      "text": "Titre I – Objet et étendue de l'assurance",
      "numbering": "TITRE I",
      "children": [
        {
          "id": "h_art_1",
          "level": 2,
          "text": "Article 1 – Énumération des garanties et des usages",
          "numbering": "ARTICLE 1",
          "children": [
            {
              "id": "h_clause_1_1",
              "level": 3,
              "text": "Clause 01 – Tous déplacements/Tournées",
              "numbering": "CLAUSE 01",
              "content": "If this usage is selected..."
            },
            {
              "id": "h_clause_1_2",
              "level": 3,
              "text": "Clause 02 – Affaires",
              "numbering": "CLAUSE 02",
              "content": "If this usage is selected..."
            }
          ]
        },
        {
          "id": "h_art_2",
          "level": 2,
          "text": "Article 2 – Territorial scope of coverage",
          "numbering": "ARTICLE 2"
        }
      ]
    },
    {
      "id": "h_titre_2",
      "level": 1,
      "text": "Titre II – Exposé des garanties",
      "numbering": "TITRE II",
      "children": [
        {
          "id": "h_art_3",
          "level": 2,
          "text": "Article 3 – Civil Liability Coverage",
          "numbering": "ARTICLE 3"
        }
      ]
    },
    {
      "id": "h_titre_3",
      "level": 1,
      "text": "Titre III – Exclusions",
      "numbering": "TITRE III"
    },
    {
      "id": "h_titre_4",
      "level": 1,
      "text": "Titre IV – Formation and Duration of Contract",
      "numbering": "TITRE IV"
    },
    {
      "id": "h_titre_5",
      "level": 1,
      "text": "Titre V – Obligations of Subscriber",
      "numbering": "TITRE V"
    }
  ]
}
```

**Improvements**:
✓ Hierarchical structure (Titre → Article → Clause)  
✓ Correct numbering preserved  
✓ 7 Titres + 28 Articles detected and ordered  
✓ Nesting relationships explicit

---

## Summary of Improvements Required

| Issue | Current | Required | Impact |
|-------|---------|----------|--------|
| **Document boundaries** | 1 merged | 4 separate | Semantic correctness |
| **Table structure** | 1 column, 13 rows | 2 columns, 5 rows | RAG accuracy |
| **Category mapping** | Broken | Preserved | No data loss |
| **Heading hierarchy** | Flat list (16) | Tree (7 Titres + 28 Articles) | Navigation, search |
| **Reading order** | Occasionally mixed | Correct | Text comprehension |
| **List structure** | Plain text | Nested lists | Semantic clarity |
| **Metadata** | None extracted | Reference + date | Document identification |

---

## Success Criteria

**All improvements must achieve**:

1. ✓ Semantic relationships preserved (not just word counts)
2. ✓ No regression in text extraction quality (>97% preservation)
3. ✓ Table cell assignments match visual PDF
4. ✓ Heading hierarchy accurately reflects document structure
5. ✓ Document boundaries correctly identified
6. ✓ Two-column reading order correct
7. ✓ Lists and paragraphs properly segmented
8. ✓ Metadata extracted when present in PDF

**Red flags to avoid**:
- ✗ Incorrect cell assignments (right numbers, wrong categories)
- ✗ Merged documents
- ✗ Flattened hierarchies
- ✗ Interleaved columns
- ✗ Section heading contamination of tables
- ✗ Lost metadata

---

**Status**: Requirements documented and prioritized  
**Next step**: Begin Phase 1 implementation (table reconstruction + document segmentation)
