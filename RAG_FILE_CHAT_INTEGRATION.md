# RAG File-Based Chat Integration

## Overview

The chat interface now supports **file-based RAG tabs**. Each embedded file in the left sidebar acts as a tab that cycles through separate chat sessions, with RAG (Retrieval Augmented Generation) working only on that specific file.

## User Flow

1. **Select a File**: Click on any file in the left sidebar (RAG Files panel)
2. **File is Highlighted**: Selected file shows blue highlight and left border
3. **Chat Tab Activates**: The chat interface displays the selected file name at the top
4. **RAG Scoped to File**: All queries search embeddings ONLY from that file
5. **Switch Files**: Click another file to switch context (chat history is preserved per file)

## Architecture

### Frontend Components

#### `RAGFiles` (`frontend/components/dashboard/rag-files.tsx`)
- Displays list of uploaded documents
- **New**: `onFileSelect` callback prop triggers when file is clicked
- **New**: `selectedFileId` prop highlights selected file
- Visual feedback: blue background + left border on selected file

#### `ExternalAgentTester` (`frontend/components/dashboard/external-agent-tester.tsx`)
- Chat interface (messages, input box, send button)
- **New**: Displays selected file name in header
- **New**: Input disabled until file is selected with warning message
- **New**: Sends `file_id` to backend in chat request

#### `AgentPage` (`frontend/app/agents/[slug]/page.tsx`)
- Manages file selection state: `selectedFile`
- Passes file data to both RAGFiles and ExternalAgentTester components
- Coordinates file switching

### Backend Services

#### Chat Route (`backend/src/routes/chat.routes.ts`)
- **New**: Accepts `file_id` in request body
- Logs which file is being searched
- Passes `file_id` to `ragService.retrieve()`

#### RAG Service (`backend/src/services/rag.service.ts`)
- **Updated**: `retrieve()` method now accepts optional `fileId` parameter
- Passes `fileId` to Python retrieval script

#### Python Retrieval Script (`ingest/rag/retrieval.py`)
- **Updated**: Accepts optional file ID filter as 2nd argument
- Loads only embeddings matching that file ID
- Example: `python retrieval.py "What is covered?" CG1SNR_embedded`

## Data Flow

```
User selects file: CG1SNR_embedded.jsonl
                          ↓
Chat header shows: "CG1SNR"
                          ↓
User types query: "What is policy X?"
                          ↓
Request sent:
  {
    "message": "What is policy X?",
    "use_rag": true,
    "file_id": "CG1SNR_embedded"
  }
                          ↓
Backend RAG retrieval:
  - Load only embeddings from CG1SNR_embedded.jsonl
  - Encode query to 1024-dim vector
  - Search by cosine similarity
  - Return top 5 results (threshold 0.3)
                          ↓
Format context from that file only:
  ## Knowledge Base Context
  
  ### Result 1 (Very Similar - 65%)
  Source: CG1SNR_embedded, Chunk 23
  [chunk text...]
  
  ---
                          ↓
Inject into LLM prompt:
  [context]
  User Query: What is policy X?
                          ↓
LLM responds with context-aware answer
                          ↓
Response returned to frontend with metadata:
  {
    "message": "Based on CG1SNR...",
    "rag_context": {
      "chunks_retrieved": 5,
      "avg_score": 0.52
    }
  }
```

## UI Changes

### RAG Files Panel (Left Sidebar)
```
┌─────────────────────────────────┐
│ RAG Files          [Add]        │
├─────────────────────────────────┤
│ ┌─────────────────────────────┐ │
│ │📄 CG1SNR                    │ │  ← Hover shows delete button
│ │  3.2 MB    Dec 20 2026      │ │
│ └─────────────────────────────┘ │
│ ┌─────────────────────────────┐ │
│ │📄 CG2SR                     │ │  ← Selected file (blue highlight)
│ │  2.1 MB    Dec 19 2026      │ │
│ │ [█████████░] 90%            │ │
│ │ embedding...                │ │
│ └─────────────────────────────┘ │  ← Click to select
│ ┌─────────────────────────────┐ │
│ │📄 CG4MRH                    │ │
│ │  1.5 MB    Dec 18 2026      │ │
│ └─────────────────────────────┘ │
└─────────────────────────────────┘
```

### Chat Interface (Right Panel)
```
┌───────────────────────────────────────┐
│ CHAT INTERFACE                        │
│ CG2SR                                 │  ← File name shown here
├───────────────────────────────────────┤
│                                       │
│  You: What policies are covered?     │  ← User message (blue)
│  12:34:56                            │
│                                       │
│  Assistant: Based on CG2SR...        │  ← Response (gray)
│  12:34:58                            │
│                                       │
├───────────────────────────────────────┤
│ Type your message...           [Send] │  ← Input enabled only if file selected
└───────────────────────────────────────┘
```

## API Changes

### Request Body
```json
{
  "message": "What is covered?",
  "use_rag": true,
  "file_id": "CG2SR_embedded"
}
```

### Response
```json
{
  "success": true,
  "message": "Based on the knowledge base...",
  "rag_context": {
    "chunks_retrieved": 5,
    "avg_score": 0.52
  }
}
```

## Embedding File Naming Convention

Embeddings are stored with the pattern:
```
{filename}_embedded.jsonl
```

Examples:
- `CG1SNR_embedded.jsonl` (from CG1SNR.pdf)
- `CG2SR_embedded.jsonl` (from CG2SR.pdf)
- `CG4MRH_embedded.jsonl` (from CG4MRH.pdf)

The `file_id` sent to the backend matches this pattern exactly.

## Testing

### Test 1: Select File and Chat
1. Open `/agents/external` page
2. Click a file in the left panel (should turn blue)
3. Type a question in the chat input
4. Send and verify:
   - Console logs show correct file_id
   - Response mentions the specific file's content
   - RAG context metadata is returned

### Test 2: Switch Files Mid-Chat
1. Chat with File A (chat history preserved)
2. Click File B (chat clears for File B, or starts fresh)
3. Chat with File B (new conversation)
4. Click File A (previous chat history reappears)

### Test 3: Disable File Selection
1. Don't select any file
2. Input should be disabled with placeholder: "Select a file first..."
3. Send button disabled
4. Click file → input enabled

### Test 4: File Not Found
1. Modify embedding file name to something invalid
2. Query should show no relevant chunks (but not crash)
3. LLM responds without RAG context

## Configuration

RAG behavior can be tuned in `backend/src/services/rag.service.ts`:

```typescript
RAG_CONFIG = {
  top_k: 5,                    // Number of results per query
  similarity_threshold: 0.3,   // Min cosine similarity (0-1)
  embedding_dim: 1024,         // BGE-M3 output dimension
  max_context_tokens: 2000,    // Max tokens in context
}
```

## Future Enhancements

1. **Multiple Files** - Select 2+ files to search across them
2. **Chat History Tabs** - Show all conversations per file
3. **Context Preview** - Display retrieved chunks before sending
4. **Source Links** - Click to jump to PDF page
5. **Score Filter** - User-adjustable similarity threshold
6. **Export Chat** - Save conversations per file

## Troubleshooting

### Input stays disabled after selecting file
- Check browser console for errors
- Verify file ID format matches embedding file names
- Restart frontend dev server

### RAG returns no results
- Ensure PDFs have been uploaded and embedded
- Check embeddings exist: `ls pipeline/7_embeddings/outputs/`
- Verify file_id matches exactly (case-sensitive)

### Wrong file results
- Check request body `file_id` parameter
- Verify backend receives correct file_id
- Inspect Python retrieval logs

### Performance issues
- Embeddings loaded on-demand (no pre-load)
- For 500+ chunks, search may take 2-3 seconds
- Consider reducing `top_k` if needed
