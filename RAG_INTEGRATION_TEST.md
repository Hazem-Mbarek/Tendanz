# RAG Integration Test

## Overview
RAG (Retrieval Augmented Generation) is now integrated into the chat endpoint. The system retrieves relevant chunks from the knowledge base before sending queries to the LLM.

## Architecture

### Components
1. **Python RAG Module** (`ingest/rag/`)
   - `rag_config.py` - RAG configuration (top_k=5, threshold=0.3)
   - `query_encoder.py` - Encodes user queries to 1024-dim BGE-M3 vectors
   - `retrieval.py` - Searches stored embeddings by cosine similarity

2. **TypeScript Service** (`backend/src/services/rag.service.ts`)
   - Orchestrates Python scripts
   - Formats retrieval results for LLM context
   - Handles graceful degradation if RAG fails

3. **Chat Route Integration** (`backend/src/routes/chat.routes.ts`)
   - Calls RAG service before LLM
   - Injects retrieved context into the prompt
   - Returns RAG metadata to frontend

## Flow

```
User Query
   ↓
[RAG Service]
   ├─ Encode query to 1024-dim vector
   ├─ Search stored embeddings
   └─ Return top 5 results with scores
   ↓
[Format Context]
   ├─ Create "Knowledge Base Context" section
   ├─ Include source, score, and chunk text
   └─ Prepend to user query
   ↓
[NVIDIA LLM]
   ├─ Receives augmented query
   ├─ Answers using context
   └─ Returns response
   ↓
API Response
   └─ message: LLM response
   └─ rag_context: { chunks_retrieved: 5, avg_score: 0.52 }
```

## Testing

### Test 1: Direct Python RAG Retrieval
```bash
cd ingest
python rag/retrieval.py "What is the main topic covered?"
```

Expected output:
- 5 results with similarity scores (0.4-0.6 range typical)
- JSON output between [JSON_OUTPUT_START] and [JSON_OUTPUT_END] markers

### Test 2: Chat Endpoint with RAG
```bash
curl -X POST http://localhost:5000/api/chat/external \
  -H "Content-Type: application/json" \
  -d '{"message": "What policies are covered?", "use_rag": true}'
```

Expected response:
```json
{
  "success": true,
  "message": "LLM response with context-aware answer",
  "rag_context": {
    "chunks_retrieved": 5,
    "avg_score": 0.52
  }
}
```

### Test 3: Disable RAG
```bash
curl -X POST http://localhost:5000/api/chat/external \
  -H "Content-Type: application/json" \
  -d '{"message": "Hello", "use_rag": false}'
```

Expected: LLM responds without context retrieval

## Configuration

RAG behavior is controlled in `backend/src/services/rag.service.ts`:

```typescript
RAG_CONFIG = {
  top_k: 5,                    // Number of results to retrieve
  similarity_threshold: 0.3,   // Min cosine similarity (0-1)
  embedding_dim: 1024,         // BGE-M3 output dimension
  max_context_tokens: 2000,    // Max tokens in context
  // ... more options
}
```

## Data Flow

1. **Embedding Storage**: `pipeline/7_embeddings/outputs/{filename}_embedded.jsonl`
   - Each line: JSON object with text, embedding (1024-dim array), metadata
   - Format: `{"text": "...", "embedding": [...], "metadata": {...}, ...}`

2. **Query Processing**:
   - User query → QueryEncoder.encode() → 1024-dim vector
   - Vector → Search against stored embeddings
   - Cosine similarity: (1 - cosine_distance) ∈ [0, 1]

3. **Result Filtering**:
   - Keep results with similarity ≥ 0.3
   - Sort by score (descending)
   - Return top 5

## Logging

Enable detailed logging by watching backend console output:

```
[RAG] Searching: "What is covered?"
[RAG] File filter: all, top_k: 5, threshold: 0.3
[RAG] Loading embeddings from 3 file(s)
[RAG] Loaded 588 chunks
[RAG] Found 5 results
[RAG] Retrieved 5 chunks (avg score: 0.52)
```

## Next Steps

1. **Frontend Integration**: Display RAG context and scores in chat UI
2. **Source Citations**: Link results back to original PDFs
3. **Performance**: Cache embeddings in memory for faster retrieval
4. **Quality**: Monitor similarity scores and adjust threshold

## Troubleshooting

### No embeddings found
- Ensure PDFs have been uploaded and embedded
- Check: `ls pipeline/7_embeddings/outputs/`
- Run: `python pipeline/8_pipeline_integration.py`

### Low similarity scores
- Try different queries or longer queries
- Adjust threshold in RAG_CONFIG
- Verify embeddings are 1024-dim (not 384-dim)

### Process crashes
- Check Python environment has torch, sentence-transformers, scipy
- Verify path to `ingest/rag/retrieval.py` is correct
- Check logs for detailed error messages
