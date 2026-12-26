# Chunking Integration Guide

## Overview
The hierarchical PDF chunking pipeline has been integrated with the existing data extraction system. When a PDF is uploaded via the frontend, the system now automatically:

1. Extracts data using the existing pipeline
2. Performs hierarchical chunking on extracted content
3. Saves chunks with breadcrumb hierarchy and metadata
4. Provides API endpoints to access and manage chunks

## Architecture

### New Components

#### 1. Chunking Service (`backend/src/services/chunking.service.ts`)
- Manages chunking process lifecycle
- Tracks progress and status
- Provides methods to load and manage chunks
- Integrates Python chunking pipeline with Node.js backend

**Key Methods:**
- `startChunking(pdfPath, productType)` - Starts chunking process
- `getProgress(fileId)` - Gets current progress
- `loadChunks(chunkFilePath)` - Loads chunks from JSONL file

#### 2. Chunking Routes (`backend/src/routes/chunking.routes.ts`)
- Provides RESTful API endpoints for chunking operations
- Endpoints:
  - `POST /api/chunking/start` - Start chunking
  - `GET /api/chunking/progress/:fileId` - Get progress
  - `GET /api/chunking/chunks?file=<filename>` - Load chunks
  - `GET /api/chunking/list` - List available chunk files
  - `GET /api/chunking/stats?file=<filename>` - Get chunk statistics

#### 3. Integration Hook (`backend/src/routes/knowledge.routes.ts`)
- Modified to automatically trigger chunking after extraction
- Uses `triggerPDFExtractionWithChunking()` instead of `triggerPDFExtraction()`
- Chains extraction → chunking in one workflow

## Workflow

```
User Upload PDF
    ↓
Knowledge.routes POST /api/knowledge/upload
    ↓
Save file to data/knowledge/files/
    ↓
Trigger triggerPDFExtractionWithChunking()
    ↓
Run Python extraction pipeline
    ↓
On completion → Start chunking service
    ↓
Run Python chunking pipeline (run_all_pdfs.py)
    ↓
Generate chunks with breadcrumb hierarchy
    ↓
Save to data/chunks/{filename}_chunks.jsonl
    ↓
Frontend polls for progress and retrieves chunks
```

## API Usage

### 1. Start Chunking Process
```bash
POST /api/chunking/start
Content-Type: application/json

{
  "pdfPath": "path/to/file.pdf",
  "productType": "auto"  // or "santé SNR", "santé SR", "MRH"
}

Response:
{
  "success": true,
  "message": "Chunking complete: 153 chunks generated",
  "outputFile": "data/chunks/CG3auto_chunks.jsonl"
}
```

### 2. Get Progress
```bash
GET /api/chunking/progress/CG3auto

Response:
{
  "success": true,
  "fileId": "CG3auto",
  "status": "complete",
  "progress": 100,
  "currentStep": "Complete",
  "message": "Successfully generated 153 chunks"
}
```

### 3. Load Chunks
```bash
GET /api/chunking/chunks?file=CG3auto_chunks.jsonl

Response:
{
  "success": true,
  "count": 153,
  "chunks": [
    {
      "chunk_id": "abc123",
      "breadcrumb": "Document",
      "text": "Document\n\nArticle 1 - ...",
      "type": "text",
      "token_count": 150,
      "page_start": 1,
      "page_end": 1,
      "tokenizer_model": "BAAI/bge-m3@main"
    },
    ...
  ]
}
```

### 4. List Chunk Files
```bash
GET /api/chunking/list

Response:
{
  "success": true,
  "count": 4,
  "files": [
    {
      "name": "CG4MRH_chunks.jsonl",
      "size": "453.77 KB",
      "created": "2026-12-26T15:09:35.000Z"
    },
    {
      "name": "CG3auto_chunks.jsonl",
      "size": "238.34 KB",
      "created": "2026-12-26T15:08:42.000Z"
    },
    ...
  ]
}
```

### 5. Get Statistics
```bash
GET /api/chunking/stats?file=CG3auto_chunks.jsonl

Response:
{
  "success": true,
  "file": "CG3auto_chunks.jsonl",
  "stats": {
    "totalChunks": 153,
    "totalTokens": 17284,
    "avgTokens": 113,
    "maxTokens": 841,
    "minTokens": 2,
    "typeDistribution": {
      "table": 16,
      "definition": 28,
      "text": 105,
      "exclusion": 4
    },
    "pageRange": {
      "min": 1,
      "max": 28
    }
  }
}
```

## Chunk Structure

Each chunk contains:

```typescript
interface ChunkedDocument {
  chunk_id: string              // Unique identifier
  breadcrumb: string            // Hierarchical path (e.g., "Document > Section > Subsection")
  text: string                  // Full chunk text with breadcrumb prepended
  type: "text" | "table" | "definition" | "exclusion"
  token_count: number           // BGE-M3 tokenizer count
  page_start: number            // Starting page
  page_end: number              // Ending page
  tokenizer_model: string       // "BAAI/bge-m3@main"
}
```

### Breadcrumb Format
The breadcrumb provides hierarchical context:
- `Document` - Table of contents
- `Glossaire` - Glossary section
- `Glossaire > CONDUCTEUR HABITUEL` - Specific glossary term
- `Clause 04 - Retraités > Article 2 - Étendue territoriale` - Nested section

### Text Format
Chunks start with breadcrumb for context:
```
Glossaire > CONDUCTEUR HABITUEL

La personne déclarée aux Dispositions Particulières et conduisant le plus souvent le véhicule assuré.
```

## Processing Pipeline

### Python Chunking Process (ingest/run_all_pdfs.py)

Steps:
1. **Parse** - Use Docling to parse PDF
2. **Clean** - Remove metadata, normalize text
3. **Structure** - Build hierarchical breadcrumb paths
4. **Chunk** - Create hierarchical chunks with breadcrumbs
5. **Merge** - Merge consecutive chunks with same breadcrumb
6. **Post-process** - Split large chunks (>800 tokens), handle metadata
7. **Save** - Write to JSONL with original filename

### Output Files

For each PDF:
- **By Doc ID**: `{doc_id}_chunks.jsonl`
- **By Filename**: `{filename}_chunks.jsonl` (preferred)

Example:
- CG3auto.pdf → `CG3auto_chunks.jsonl` (153 chunks)
- CG4MRH.pdf → `CG4MRH_chunks.jsonl` (273 chunks)

## Integration Points

### 1. File Upload Flow
- User uploads PDF via `/api/knowledge/upload`
- Triggers extraction + chunking automatically
- Frontend polls `/api/extraction-progress/:fileId` to track progress

### 2. Chunk Access
- After chunking completes, chunks available via `/api/chunking/chunks`
- Frontend can browse, search, or display chunks
- Statistics available via `/api/chunking/stats`

### 3. Knowledge Base Integration
- Chunks can be indexed for semantic search
- Breadcrumb hierarchy enables faceted search
- Token counts enable streaming/pagination

## Configuration

### Product Types
- `auto` - Insurance auto (CG3auto.pdf)
- `santé SNR` - Health insurance SNR (CG1SNR.pdf)
- `santé SR` - Health insurance SR (CG2SR.pdf)
- `MRH` - Property/liability (CG4MRH.pdf)

### Chunking Parameters
Configured in `ingest/chunk_hierarchical.py`:
- **Token Hard Max**: 800 tokens per chunk
- **Tokenizer**: BAAI/bge-m3@main (BGE-M3)
- **Split Strategy**: Hierarchical breadcrumb → paragraphs → sentences

### Environment
- Python 3.8+
- Dependencies: Docling, transformers, torch
- Timeout: 30 minutes per PDF

## Frontend Integration

### Suggested UI Components

1. **Upload Progress Monitor**
```javascript
// Poll progress during extraction + chunking
GET /api/extraction-progress/:fileId
GET /api/chunking/progress/:fileId
```

2. **Chunk Browser**
```javascript
// Load and display chunks
GET /api/chunking/chunks?file=CG3auto_chunks.jsonl

// Show statistics
GET /api/chunking/stats?file=CG3auto_chunks.jsonl
```

3. **Chunk Inspector**
```javascript
// Display individual chunk with:
// - Breadcrumb hierarchy
// - Full text with formatting
// - Metadata (tokens, pages, type)
// - Type indicators (table, definition, etc)
```

## Troubleshooting

### Chunks Not Generated
1. Check extraction completed: `GET /api/extraction-progress/:fileId`
2. Verify Python environment has chunking dependencies
3. Check logs for errors in chunking service
4. Ensure file path is correct

### High Token Counts
- Some complex sections may exceed 800 tokens after post-processing
- Pipeline attempts sentence-level splits but may not achieve perfect size
- Document structure determines splitting effectiveness

### Memory Issues
- Large PDFs (79+ pages like MRH) require significant memory
- Chunking is memory-intensive; ensure 8GB+ available
- Run processing during off-peak hours for large batches

## Performance Metrics

### Benchmarks (on 4-core system)

| PDF | Pages | Elements | Chunks | Time |
|-----|-------|----------|--------|------|
| CG1SNR.pdf | 25 | 821 | 143 | ~2 min |
| CG2SR.pdf | 5 | 307 | 51 | ~30 sec |
| CG3auto.pdf | 28 | 884 | 153 | ~2.5 min |
| CG4MRH.pdf | 78 | 2164 | 273 | ~8 min |

### Chunk Statistics

| Metric | Min | Avg | Max |
|--------|-----|-----|-----|
| Token Count | 2 | 115 | 841 |
| Chunk Size | - | - | - |
| Processing Time per PDF | 30s | 3.1m | 8m |

## Future Enhancements

1. **Incremental Chunking** - Only re-chunk modified sections
2. **Custom Chunk Sizes** - Allow per-document configuration
3. **Chunk Indexing** - Build vector index for semantic search
4. **Chunk Versioning** - Track chunk history and diffs
5. **Parallel Processing** - Process multiple PDFs concurrently
6. **Quality Metrics** - Track chunk quality, coherence scores

## Support

For issues or questions:
1. Check logs: `backend/pdf_extraction_output/*.log`
2. Review chunk files: `data/chunks/*.jsonl`
3. Test with sample PDFs first
4. Contact development team with file and error logs
