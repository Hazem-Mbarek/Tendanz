# Test RAG File-Based Chat

## Prerequisites

1. Backend running: `npm run dev` (from `backend/` folder)
2. Frontend running: `npm run dev` (from `frontend/` folder)
3. At least one PDF uploaded with embeddings
4. Embeddings exist: `pipeline/7_embeddings/outputs/*.jsonl`

## Manual Testing

### Step 1: Navigate to Chat
```
Open: http://localhost:3000/agents/external
```

### Step 2: Verify Files Load
- Left sidebar shows "RAG Files" with uploaded documents
- Each file shows name, size, and last updated date
- Add button works to upload more files

### Step 3: Select a File
- Click on a file in the left panel
- File should highlight with blue background
- Left border becomes blue
- Chat header shows file name (e.g., "CG2SR")
- Input box enables with placeholder "Type your message..."

### Step 4: Chat with File
```
Message: "What is covered in this document?"
Expected:
  - Response references content from that specific file
  - Console shows: [RAG] Retrieved X chunks
  - Response includes relevant information from that file
```

### Step 5: Switch Files
- Click a different file
- Chat header updates with new file name
- Input placeholder still shows "Type your message..."
- Send another query
- Verify response is from the new file

### Step 6: Verify RAG Scoping
```
File A: "What policies are mentioned?"
  Response references only File A content

File B: "What policies are mentioned?"
  Response references only File B content
  (should be different from File A)
```

## Console Logging Verification

### Expected Logs When Selecting File
```
[RAG-FILES] File selected: {id, name}
[RAG-FILES] Setting selectedFileId: "CG2SR_embedded"
```

### Expected Logs When Sending Message
```
[EXTERNAL-TESTER] Sending message: "Your query"
[EXTERNAL-TESTER] Selected file: "CG2SR_embedded"
[EXTERNAL-TESTER] Request body: {message, use_rag: true, file_id}
```

### Expected Backend Logs
```
[CHAT-EXTERNAL] [REQ-...] Message: "Your query"
[CHAT-EXTERNAL] [REQ-...] RAG enabled: true
[CHAT-EXTERNAL] [REQ-...] File ID: CG2SR_embedded
[RAG] Searching: "Your query"...
[RAG] File filter: CG2SR_embedded, top_k: 5, threshold: 0.3
[RAG] Loaded 100 chunks  (from that file only)
[RAG] Retrieved 5 chunks (avg score: 0.52)
```

## API Testing with cURL

### Test 1: Chat with File ID
```powershell
$body = @{
    message = "What is the main topic?"
    use_rag = $true
    file_id = "CG2SR_embedded"
} | ConvertTo-Json

curl -X POST http://localhost:5000/api/chat/external `
  -H "Content-Type: application/json" `
  -d $body
```

Expected response:
```json
{
  "success": true,
  "message": "Based on CG2SR...",
  "rag_context": {
    "chunks_retrieved": 5,
    "avg_score": 0.52
  }
}
```

### Test 2: Chat Without File ID (Should Fail)
```powershell
$body = @{
    message = "What is covered?"
    use_rag = $true
} | ConvertTo-Json

curl -X POST http://localhost:5000/api/chat/external `
  -H "Content-Type: application/json" `
  -d $body
```

Frontend should show alert: "Please select a file from the left panel"

### Test 3: Chat with Non-Existent File ID
```powershell
$body = @{
    message = "What is covered?"
    use_rag = $true
    file_id = "NONEXISTENT_embedded"
} | ConvertTo-Json

curl -X POST http://localhost:5000/api/chat/external `
  -H "Content-Type: application/json" `
  -d $body
```

Expected: LLM responds without RAG context (graceful degradation)

## Test Checklist

- [ ] Files load in left sidebar
- [ ] File selection highlights correctly
- [ ] Chat header shows selected file name
- [ ] Input disabled when no file selected
- [ ] Input enabled after file selection
- [ ] Can send messages with file selected
- [ ] Response contains relevant content from that file
- [ ] Can switch files and chat continues
- [ ] Different files produce different responses
- [ ] Console logs show correct file_id
- [ ] Backend logs show file filtering
- [ ] No errors in browser console
- [ ] No errors in backend console

## Performance Testing

### Load Many Chunks
```
File with 500+ chunks
Query: "What is policy X?"

Expected:
  - Search completes in 2-5 seconds
  - Returns top 5 most similar chunks
  - No memory issues or crashes
```

### Rapid File Switching
```
1. Click File A → Chat
2. Click File B → Chat
3. Click File A → Chat
4. Repeat 5 times quickly

Expected:
  - Smooth transitions
  - No pending requests mix up
  - Correct file context maintained
```

## Debug Commands

### Check Embedding Files Exist
```powershell
Get-ChildItem pipeline\7_embeddings\outputs\ -Name
```

### Test RAG Retrieval Directly
```powershell
cd ingest
python rag/retrieval.py "What is covered?" CG2SR_embedded
```

### Check File ID Format
Embeddings should be named:
```
{filename}_embedded.jsonl
```

Verify in backend request matches this exactly.

## Gotchas

1. **File ID Case Sensitive** - Use exact case from filesystem
2. **No Auto-Deselect** - File stays selected even if deleted
3. **Chat Clears on Page Reload** - Messages aren't persisted
4. **Embeddings Required** - Must complete extraction before RAG works
5. **Similarity Threshold** - If threshold too high, no results
