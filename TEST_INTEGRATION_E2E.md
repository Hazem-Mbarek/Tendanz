# End-to-End Integration Test

## What's Integrated

✅ **Frontend** (`frontend/components/dashboard/rag-files.tsx`)
- Add file button triggers PDF upload
- After upload, file shows "Extracting" status with spinner
- Polls backend every 2 seconds to check extraction status
- Status updates when extraction completes

✅ **Backend Routes** (`backend/src/routes/knowledge.routes.ts`)
- POST `/api/knowledge/upload` - Accepts PDF file and triggers extraction
- GET `/api/knowledge/extraction-status/:fileId` - Checks if extraction is complete
- Extraction happens asynchronously (doesn't block upload response)

✅ **Python Pipeline** (`backend/src/pdf_ingestion/pipeline.py`)
- Entry point: `python pipeline.py <pdf_file_path>`
- Runs Steps 1-7 of extraction
- Outputs JSON to `backend/pdf_extraction_output/FILE_*.json`
- Generic classification (no hardcoded terms)

---

## How It Works

### Step 1: User Adds File
```
User clicks "Add" button
↓
File picker opens (PDF only)
↓
User selects PDF
```

### Step 2: Upload Triggers Extraction
```
POST /api/knowledge/upload with file
↓
Backend receives file → saves to data/knowledge/files/
↓
Backend spawns async Python extraction process
↓
Returns immediately with file info
↓
Frontend adds file to list with "Extracting" status
```

### Step 3: Frontend Polls for Completion
```
Every 2 seconds while extracting:
  GET /api/knowledge/extraction-status/:fileId
  ↓
  Backend checks if extraction JSON exists
  ↓
  Returns { extracted: true/false }
```

### Step 4: Extraction Complete
```
Python pipeline finishes
↓
JSON output saved: backend/pdf_extraction_output/FILE_*.json
↓
Frontend detects completion
↓
Removes "Extracting" status badge
```

---

## Test Flow

### Manual Test

1. **Build backend**:
   ```bash
   cd backend
   npm run build
   ```

2. **Start backend** (in separate terminal):
   ```bash
   cd backend
   npm run dev
   ```
   
3. **Start frontend** (in separate terminal):
   ```bash
   cd frontend
   npm run dev
   ```

4. **In browser**:
   - Go to `http://localhost:3000`
   - Navigate to RAG Files section
   - Click "Add" button
   - Select the test PDF: `data/knowledge/files/1798060581948-CG4MRH.pdf`
   - Watch the "Extracting" status appear
   - Wait 10-30 seconds for extraction to complete
   - Status badge disappears when done

5. **Verify extraction output**:
   ```bash
   # Check if JSON was created
   ls -la backend/pdf_extraction_output/
   
   # View latest extraction result
   cat backend/pdf_extraction_output/FILE_*.json | python -m json.tool | head -100
   ```

---

## Expected Output

### Frontend
```
FILE BEFORE EXTRACTION:
[PDF Icon] 1798060581948-CG4MRH.pdf
4.00 MB | 12/23/2026 10:16 PM

FILE DURING EXTRACTION:
[PDF Icon] 1798060581948-CG4MRH.pdf [⟳ Extracting]
4.00 MB | 12/23/2026 10:16 PM

FILE AFTER EXTRACTION:
[PDF Icon] 1798060581948-CG4MRH.pdf
4.00 MB | 12/23/2026 10:16 PM
(badge gone)
```

### Backend Logs
```
[KNOWLEDGE] Starting PDF extraction for: /path/to/file.pdf
[EXTRACTION-STDOUT] [PDF-PIPELINE] PDF Validation: SUCCESS
[EXTRACTION-STDOUT] [PDF-PIPELINE] Text Extraction: SUCCESS
[EXTRACTION-STDOUT] [PDF-PIPELINE] Classification: SUCCESS
[EXTRACTION-STDOUT] ...
[KNOWLEDGE] PDF extraction completed successfully
```

### JSON Output Structure
```json
{
  "schema_version": "1.0",
  "file": {
    "file_id": "FILE_...",
    "page_count": 79,
    "sha256": "..."
  },
  "documents": [{
    "document_id": "DOC_...",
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
    "tables": [...],
    "sections": [...]
  }]
}
```

---

## Files Modified/Created

### Frontend
- `frontend/components/dashboard/rag-files.tsx` - Added extraction status tracking and polling

### Backend
- `backend/src/routes/knowledge.routes.ts` - Added extraction trigger and status check
- `backend/src/pdf_ingestion/pipeline.py` - Added CLI entry point with sys.argv support

### New Test Files
- `backend/test_integration.py` - Integration test script
- `backend/pdf_extraction_output/` - Extraction results (created automatically)

---

## Troubleshooting

### "Extracting" badge doesn't appear
- Check browser console for errors
- Verify backend URL in `.env`: `NEXT_PUBLIC_BACKEND_URL`

### Extraction never completes
- Check backend logs for Python errors
- Verify PDF is valid: `python backend/test_pdf_pipeline.py`
- Check `backend/pdf_extraction_output/` for JSON file

### "Failed to upload file" error
- Check file size (should be < 100MB)
- Ensure file is PDF format
- Check backend `/upload` endpoint logs

### Python extraction not running
- Verify Python path: `which python` (Unix) or `where python` (Windows)
- Check dependencies: `pip list | grep pymupdf`
- Run test manually: `cd backend && python src/pdf_ingestion/pipeline.py ../data/knowledge/files/1798060581948-CG4MRH.pdf`

---

## Next Steps (Optional)

1. **Show extraction results**: Add button to view extracted JSON
2. **Search results**: Index extracted text for RAG search
3. **Batch processing**: Allow multiple file uploads
4. **Background jobs**: Move extraction to separate queue system (Bull, Celery)
5. **Progress UI**: Show real extraction progress (pages extracted, tables found, etc.)

---

## Summary

The extraction pipeline is now fully integrated:
- ✅ Users upload PDFs via frontend
- ✅ Extraction triggers automatically
- ✅ Status updates in real-time
- ✅ Works with generic extraction (any French document)
- ✅ No hardcoded domain terminology
