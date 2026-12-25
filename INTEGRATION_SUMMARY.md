# PDF Extraction Pipeline - Frontend Integration Complete

## Status: ✅ FULLY INTEGRATED

When you upload a PDF file, the extraction pipeline now **automatically launches**.

---

## What Changed

### Frontend (`frontend/components/dashboard/rag-files.tsx`)
```typescript
// Now tracks extraction status
interface RAGFile {
  extractionStatus?: "pending" | "processing" | "completed" | "failed"
}

// Polls every 2 seconds during extraction
useEffect(() => {
  if (extractingIds.size === 0) return
  const interval = setInterval(() => fetchFiles(), 2000)
  return () => clearInterval(interval)
}, [extractingIds])

// Shows "Extracting" badge while processing
{extractingIds.has(file.id) && (
  <span>⟳ Extracting</span>
)}
```

### Backend (`backend/src/routes/knowledge.routes.ts`)
```typescript
// POST /api/knowledge/upload
// 1. Saves file
// 2. Triggers async extraction
// 3. Returns immediately

function triggerPDFExtraction(filePath: string) {
  spawn("python", [extractionScript, filePath])
}
```

### Backend Routes Added
```
POST   /api/knowledge/upload          → Accepts PDF, triggers extraction
GET    /api/knowledge/extraction-status/:fileId → Checks if done
```

---

## User Flow

```
1. Click "Add" button
   ↓
2. Select PDF file
   ↓
3. Upload happens
   ↓
4. File appears with "⟳ Extracting" badge
   ↓
5. Backend runs Python extraction (async)
   ↓
6. Frontend polls status every 2 seconds
   ↓
7. Status updates when extraction completes
   ↓
8. Badge disappears, file ready
```

---

## Extraction Output

**Location**: `backend/pdf_extraction_output/FILE_*.json`

**Generic (No Hardcoding)**:
```json
{
  "language": "french",
  "category": {
    "value": "legal_contract",
    "confidence": "high"
  },
  "document_type": {
    "value": "schedule_table",
    "confidence": "high"
  },
  "coverage_completeness": "partial",
  "raw_text": "...",
  "headings": [...],
  "tables": [...]
}
```

---

## How It Works Behind The Scenes

### 1. Upload Triggers Extraction
```javascript
// Frontend sends file
fetch('/api/knowledge/upload', { method: 'POST', body: formData })
  
// Backend immediately responds
↓ (doesn't wait for extraction)

// Backend spawns extraction in background
spawn('python', ['pipeline.py', filePath])
```

### 2. Extraction Runs Asynchronously
```bash
# Backend runs this in separate process
python backend/src/pdf_ingestion/pipeline.py /path/to/file.pdf

# Steps executed:
# 1. Validate PDF
# 2. Check duplicates
# 3. Extract text
# 4. Classify (generic patterns)
# 5. Detect structure
# 6. Extract tables
# 7. Create JSON output
```

### 3. Frontend Polls For Status
```javascript
// Every 2 seconds
GET /api/knowledge/extraction-status/:fileId

// Backend checks if JSON exists
// Returns { extracted: true/false }

// When true, frontend stops polling
```

---

## Files Modified

| File | Change |
|------|--------|
| `frontend/components/dashboard/rag-files.tsx` | Added extraction state, polling, status badge |
| `backend/src/routes/knowledge.routes.ts` | Added extraction trigger and status endpoint |
| `backend/src/pdf_ingestion/pipeline.py` | Added CLI entry point (sys.argv support) |

---

## Ready to Test

### Quick Test
```bash
# 1. Build backend
cd backend && npm run build

# 2. Start backend (Terminal 1)
npm run dev

# 3. Start frontend (Terminal 2)
cd frontend && npm run dev

# 4. In browser
# Navigate to RAG Files
# Click "Add"
# Select PDF
# Watch extraction status update
```

### Verify Extraction Output
```bash
# Check extraction results
ls -la backend/pdf_extraction_output/

# View latest extraction
cat backend/pdf_extraction_output/FILE_*.json | python -m json.tool
```

---

## Pipeline Steps (Automatic)

✅ Step 1: Validate PDF  
✅ Step 2: Deduplication check  
✅ Step 3: Text extraction  
✅ Step 4: Generic classification  
✅ Step 5: Structure detection  
✅ Step 6: Table extraction  
✅ Step 7: JSON output  

---

## Key Features

✅ **Automatic** - No manual trigger needed  
✅ **Non-blocking** - Upload returns immediately  
✅ **Real-time Status** - Frontend shows extraction progress  
✅ **Generic** - Works with any French document  
✅ **Async** - Extraction runs in background  
✅ **No Hardcoding** - All patterns are domain-agnostic  

---

## What's Next (Optional)

- Display extraction results in UI
- Show extracted content (text, tables, headings)
- Index results for RAG search
- Add batch processing
- Move to background job queue (Bull/Celery)

---

## Done ✅

Frontend and backend are now fully integrated with automatic PDF extraction on upload.
