# User Prompt to LLM Response Flow - Architecture Documentation

This document traces the actual path a user message takes from the frontend UI through RAG retrieval to the NVIDIA LLM and back to the user.

---

## 1. USER INPUT (Frontend)

### Location: `frontend/components/dashboard/external-agent-tester.tsx`

**User Actions:**
1. Types message in chat input box: `"What is covered?"`
2. Clicks Send button or presses Enter
3. Component triggers `handleClientSend()` function

**Initial State:**
- `clientInput`: `"What is covered?"`
- `selectedFileId`: `"CG2SR_embedded"` (from RAG Files panel)
- `isLoading`: `false`

**Console Output:**
```
[EXTERNAL-TESTER] Sending message: What is covered?
[EXTERNAL-TESTER] Selected file: CG2SR_embedded
[EXTERNAL-TESTER] Request body: { message, use_rag: true, file_id }
```

---

## 2. MESSAGE PREPARATION (Frontend)

The frontend creates a request object:

```typescript
const requestBody = {
  message: "What is covered?",           // User query
  use_rag: true,                         // Enable RAG retrieval
  file_id: "CG2SR_embedded"              // Scoped to selected file
}
```

**Key Decision Point:**
- If no file selected: Shows alert "Please select a file..." and stops
- Otherwise: Continues to backend

---

## 3. HTTP REQUEST (Frontend → Backend)

**HTTP POST Request:**
```
POST http://localhost:5000/api/chat/external
Content-Type: application/json

{
  "message": "What is covered?",
  "use_rag": true,
  "file_id": "CG2SR_embedded"
}
```

**Frontend adds message to UI immediately** (optimistic update):
```typescript
const newMessage = {
  id: "1234567890",
  text: "What is covered?",
  sender: "client",
  timestamp: new Date(),
}
onAddMessage(newMessage)  // Stored in Agent Store with file_id key
```

---

## 4. BACKEND RECEIVES REQUEST

### Location: `backend/src/routes/chat.routes.ts`

**Route Handler:** `POST /api/chat/external`

**Step 1: Parse and Validate**
```
Request ID: REQ-1703784675000-abc123
Timestamp: 2026-12-28T17:44:35Z
Message: "What is covered?"
RAG enabled: true
File ID: CG2SR_embedded
```

**Validation Checks:**
- ✓ Message exists and is string
- ✓ Message not empty
- Returns 400 if invalid

**Console Output:**
```
[CHAT-EXTERNAL] [REQ-...] === INCOMING REQUEST ===
[CHAT-EXTERNAL] [REQ-...] Message: "What is covered?"
[CHAT-EXTERNAL] [REQ-...] RAG enabled: true
[CHAT-EXTERNAL] [REQ-...] File ID: CG2SR_embedded
```

---

## 5. RAG CONTEXT RETRIEVAL

### Location: `backend/src/services/rag.service.ts` → Python

**Decision:** `enableRag && ragService.shouldUseRAG(message)` → `true`

**Step 2a: Check if Query Qualifies for RAG**
```typescript
shouldUseRAG(query):
  - query.length < 5 → false (too short)
  - query.startsWith("/") → false (command)
  - Otherwise → true
```

Result: `"What is covered?"` has 18 chars → qualifies ✓

**Step 2b: Spawn Python Retrieval Script**
```typescript
const retrievalScript = "ingest/rag/retrieval.py"
const args = [retrievalScript, "What is covered?", "CG2SR_embedded", "5"]

spawn("python", args, {
  cwd: "ingest/",
})
```

**Console Output:**
```
[CHAT-EXTERNAL] [REQ-...] → Retrieving RAG context...
[RAG] Searching: "What is covered?"...
[RAG] File filter: CG2SR_embedded, top_k: 5, threshold: 0.6
```

---

## 6. PYTHON RAG PIPELINE

### Location: `ingest/rag/retrieval.py` and related modules

**Step 3a: Load Query Encoder**
```python
from ingest.rag.query_encoder import QueryEncoder

encoder = QueryEncoder()  # Loads BAAI/bge-m3 model
```

**Output:** Loaded 1024-dim encoder

**Step 3b: Encode User Query**
```python
query_embedding = encoder.encode("What is covered?")
# Result: [0.234, -0.156, 0.892, ... 1024 values]
```

**Console Output:**
```
[RAG] Loading query encoder: BAAI/bge-m3
[RAG] Query encoder loaded (dim: 1024)
```

**Step 3c: Load Stored Embeddings**
```python
embeddings_dir = "pipeline/7_embeddings/outputs/"
embedding_file = "CG2SR_embedded.jsonl"

# Load only embeddings from selected file
chunks = load_embeddings("CG2SR_embedded")
```

**Console Output:**
```
[RAG] Loading embeddings from 1 file(s)
[RAG] Loaded 285 chunks
```

**Step 3d: Similarity Search**
```python
from scipy.spatial.distance import cdist

# Calculate cosine similarity for all chunks
distances = cdist([query_embedding], all_embeddings, metric='cosine')
similarities = 1 - distances  # Convert to similarities (0-1)

# Filter by threshold (0.6)
valid_results = [chunk for chunk, score in zip(chunks, similarities) 
                 if score >= 0.6]
```

**Step 3e: Rank and Return Top 5**
```python
sorted_results = sorted(valid_results, 
                       key=lambda x: x['score'], 
                       reverse=True)[:5]

# Output JSON
results = [
  {
    "text": "Coverage includes...",
    "score": 0.72,
    "file_id": "CG2SR_embedded",
    "chunk_index": 23,
    ...
  },
  ...
]

# Print wrapped in markers for backend parsing
print("[JSON_OUTPUT_START]")
print(json.dumps(results, indent=2))
print("[JSON_OUTPUT_END]")
```

**Console Output (Python):**
```
[RAG] Found 5 results
[RAG] Results below quality threshold: 2
[RAG] Valid results: 3 (above 0.6)

[JSON_OUTPUT_START]
[
  {
    "text": "...",
    "score": 0.72,
    ...
  },
  ...
]
[JSON_OUTPUT_END]
```

---

## 7. BACKEND PROCESSES RAG RESULTS

### Location: `backend/src/routes/chat.routes.ts`

**Step 4a: Parse Python Output**
```typescript
// Extract JSON from stdout between markers
const startIdx = stdout.indexOf("[JSON_OUTPUT_START]")
const endIdx = stdout.indexOf("[JSON_OUTPUT_END]")
const jsonStr = stdout.substring(startIdx + length, endIdx)
const results = JSON.parse(jsonStr)
```

**Results Object:**
```typescript
{
  results: [
    {
      text: "Policy covers auto damage...",
      score: 0.72,
      file_id: "CG2SR_embedded",
      chunk_index: 23,
    },
    ...
  ],
  query: "What is covered?",
  total_chunks: 3,
  avg_score: 0.68
}
```

**Step 4b: Quality Check**
```typescript
if (ragResponse.avg_score >= 0.55) {  // Threshold: 0.55
  contextString = ragService.formatContext(ragResponse)
  // Format as readable context for LLM
} else {
  contextString = ""  // No context if below threshold
  // LLM will be forced to say "not found"
}
```

**Console Output:**
```
[CHAT-EXTERNAL] [REQ-...] ✓ Retrieved 3 chunks (avg score: 0.68)
[CHAT-EXTERNAL] [REQ-...] → Message WITH context (1250 chars)
```

**Step 4c: Format Context**
```typescript
contextString = `
## Knowledge Base Context

### Result 1 (Very similar - 72%)
Source: CG2SR_embedded, Chunk 23

Policy covers auto damage including...

---

### Result 2 (Similar - 65%)
Source: CG2SR_embedded, Chunk 45

Exclusions: intentional damage...

---
`
```

---

## 8. BUILD FINAL MESSAGE WITH SYSTEM PROMPT

### Location: `backend/src/routes/chat.routes.ts`

**Step 5a: Combine Context + Query**
```typescript
let finalMessage = message

if (contextString) {
  finalMessage = `${contextString}\n\n---QUESTION---\n${message}`
} else {
  finalMessage = message  // Just the query, no context
}
```

**Step 5b: Prepare System Prompts**
```typescript
// System Prompt 1: Insurance CG Analysis Rules
RAG_SYSTEM_PROMPT = `Tu es un assistant spécialisé dans l'analyse 
des Conditions Générales...`

// System Prompt 2: Strict No Context Policy
STRICT_NO_CONTEXT_POLICY = `RESTRICTION SYSTÈME CRITIQUE:
Tu es strictement interdit de répondre en utilisant 
ta connaissance générale...`

// Combine both
const combinedSystemPrompt = 
  `${RAG_SYSTEM_PROMPT}\n\n${STRICT_NO_CONTEXT_POLICY}`
```

**Console Output:**
```
[CHAT-EXTERNAL] [REQ-...] → Message WITH context (1250 chars)
[CHAT-EXTERNAL] [REQ-...] → Sending to NVIDIA with comprehensive insurance CG system prompt...
```

---

## 9. SEND TO NVIDIA LLM

### Location: `backend/src/services/nvidia.service.ts`

**Step 6a: Prepare OpenAI-Compatible Message Format**
```typescript
const messages = [
  {
    role: "system",
    content: combinedSystemPrompt  // ~3000 chars
  },
  {
    role: "user",
    content: finalMessage  // ~1500 chars (context + query)
  }
]
```

**Step 6b: Call NVIDIA API**
```typescript
const response = await axios.post(
  "https://integrate.api.nvidia.com/v1/chat/completions",
  {
    model: "nvidia/nemotron-4-340b-instruct",
    messages: messages,
    temperature: 1,
    top_p: 0.95,
    max_tokens: 16384,
  },
  {
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${NVIDIA_API_KEY}`,
    },
    timeout: 120000,
  }
)
```

**Console Output:**
```
[NVIDIA] === START sendMessage ===
[NVIDIA] System prompt provided: true
[NVIDIA] System prompt length: 3245
[NVIDIA] Model: nvidia/nemotron-4-340b-instruct
[NVIDIA] Base URL: https://integrate.api.nvidia.com/v1
[NVIDIA] Request payload: {...}
```

---

## 10. NVIDIA LLM PROCESSES REQUEST

**What the LLM Receives:**

```
SYSTEM ROLE (3245 chars):
"Tu es un assistant spécialisé dans l'analyse des Conditions 
Générales des contrats d'assurance.

MISSION: Répondre aux questions en utilisant exclusivement 
les informations présentes dans le CONTEXTE documentaire fourni.

[Insurance CG analysis rules...]

RESTRICTION SYSTÈME CRITIQUE:
Tu es strictement interdit de répondre en utilisant ta 
connaissance générale ou information de ta mémoire.
Tu ne DOIS JAMAIS:
- Répondre en utilisant ta connaissance générale
- Identifier des personnes absentes du contexte
- Expliquer que le contexte est manquant puis répondre quand même
...

Si aucun passage pertinent ne permet de répondre, retourne 
EXACTEMENT la phrase suivante:
'Je ne dispose pas d'information sur ce sujet dans la base de connaissances fournie.'"

USER ROLE (1500 chars):
"## Knowledge Base Context

### Result 1 (Very similar - 72%)
Source: CG2SR_embedded, Chunk 23

Policy covers auto damage including collision, 
theft, and weather damage...

### Result 2 (Similar - 65%)
...

---QUESTION---
What is covered?"
```

**LLM Decision:**
1. Sees system prompts enforce French-only, context-only responses
2. Sees provided context (chunks with 72% and 65% similarity)
3. Question: "What is covered?"
4. Generates response using ONLY provided context

---

## 11. LLM GENERATES RESPONSE

**Example Output:**

```
Selon les documents fournis, les garanties 
incluent les dommages automobiles tels que:

- Les dommages par collision
- Le vol du véhicule  
- Les dommages météorologiques

[Source: CG2SR_embedded, Chunk 23]

Les exclusions principales sont les dommages 
intentionnels et l'usure normale.

[Source: CG2SR_embedded, Chunk 45]
```

**Key Properties:**
- Language: French (enforced by system prompt)
- Based on context: Yes (references specific chunks)
- Truthful: Yes (only uses provided information)

---

## 12. RESPONSE RETURNS TO BACKEND

### Location: `backend/src/services/nvidia.service.ts`

**Step 7a: Extract Response**
```typescript
const content = response.data.choices[0].message.content
```

**Step 7b: Return to Route Handler**
```typescript
return content  // "Selon les documents fournis..."
```

**Console Output:**
```
[NVIDIA] Response status: 200
[NVIDIA] Response content length: 456
[NVIDIA] === END sendMessage ===
```

---

## 13. BACKEND RETURNS TO FRONTEND

### Location: `backend/src/routes/chat.routes.ts`

**Step 8a: Prepare Response**
```typescript
const response = {
  success: true,
  message: "Selon les documents fournis...",  // LLM response
  rag_context: {
    chunks_retrieved: 3,
    avg_score: 0.68
  }
}

return res.json(response)
```

**Console Output:**
```
[CHAT-EXTERNAL] [REQ-...] ✓ Response received: 456 chars
[CHAT-EXTERNAL] [REQ-...] Processing time: 2847ms
[CHAT-EXTERNAL] [REQ-...] === RESPONSE SENT ===
```

---

## 14. FRONTEND DISPLAYS RESPONSE

### Location: `frontend/components/dashboard/external-agent-tester.tsx`

**Step 9a: Receive Response**
```typescript
const data = await response.json()
// data = {
//   success: true,
//   message: "Selon les documents fournis...",
//   rag_context: { chunks_retrieved: 3, avg_score: 0.68 }
// }
```

**Step 9b: Create Server Message**
```typescript
const serverResponse = {
  id: "1234567891",
  text: "Selon les documents fournis...",
  sender: "server",
  timestamp: new Date(),
}
onAddMessage(serverResponse)  // Add to chat history (stored with file_id)
```

**Step 9c: Render in Chat UI**
```
Chat display shows:

[User] What is covered?

[Assistant] Selon les documents fournis, les garanties 
incluent les dommages automobiles tels que:
- Les dommages par collision
- Le vol du véhicule
- Les dommages météorologiques
[Source: CG2SR_embedded, Chunk 23]
```

---

## COMPLETE FLOW SUMMARY

```
┌─────────────────────────────────────────────────────────────┐
│ FRONTEND (Next.js)                                          │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ User Types: "What is covered?"                           ││
│ │ Selected File: CG2SR_embedded                            ││
│ │ onClick: handleClientSend()                              ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ POST /api/chat/external
                         │ {message, use_rag, file_id}
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ BACKEND (Node.js/Express)                                   │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ Chat Route Handler                                       ││
│ │ 1. Validate request                                      ││
│ │ 2. Check RAG eligibility                                 ││
│ │ 3. → Spawn Python RAG                                    ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ spawn("python", args, {cwd: ingest})
                         │ Args: [retrieval.py, query, file_id]
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ PYTHON RAG PIPELINE                                         │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ 1. Load QueryEncoder (BAAI/bge-m3)                       ││
│ │ 2. Encode query to 1024-dim vector                       ││
│ │ 3. Load embeddings from CG2SR_embedded.jsonl             ││
│ │ 4. Cosine similarity search                              ││
│ │ 5. Filter by threshold (0.6)                             ││
│ │ 6. Return top 5 as JSON                                  ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ stdout: [JSON_OUTPUT_START]...
                         │ Parsed by backend
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ BACKEND (Continued)                                         │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ RAG Service Results: {results, avg_score}                ││
│ │ 1. Check quality (avg_score >= 0.55)                     ││
│ │ 2. Format context from chunks                            ││
│ │ 3. Combine system prompts                                ││
│ │ 4. Build final message: context + query                  ││
│ │ 5. → Send to NVIDIA API                                  ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ axios.post(nvidia_api_url)
                         │ {
                         │   model: nemotron-4-340b,
                         │   messages: [
                         │     {role: system, content: ...},
                         │     {role: user, content: ...}
                         │   ]
                         │ }
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ NVIDIA LLM API                                              │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ Model: nvidia/nemotron-4-340b-instruct                   ││
│ │ 1. Receives system prompts (strict rules)                ││
│ │ 2. Receives user message (context + query)               ││
│ │ 3. Generates response in French                          ││
│ │ 4. Only uses provided context                            ││
│ │ 5. Cites sources                                         ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ response: {choices: [{message: {content}}]}
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ BACKEND (Final)                                             │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ 1. Extract LLM response                                  ││
│ │ 2. Build ChatResponse: {success, message, rag_context}   ││
│ │ 3. Return JSON to frontend                               ││
│ └──────────────────────────────────────────────────────────┘│
└────────────────────────┬────────────────────────────────────┘
                         │ res.json({...})
                         ▼
┌─────────────────────────────────────────────────────────────┐
│ FRONTEND (Final)                                            │
│ ┌──────────────────────────────────────────────────────────┐│
│ │ 1. Receive response JSON                                 ││
│ │ 2. Create server message object                          ││
│ │ 3. Add to chat history via Agent Store                   ││
│ │ 4. Render in chat UI with MarkdownRenderer               ││
│ │ 5. User sees: Response with sources in French            ││
│ └──────────────────────────────────────────────────────────┘│
└─────────────────────────────────────────────────────────────┘
```

---

## KEY ARCHITECTURAL DECISIONS

| Decision | Implementation | Why |
|----------|-----------------|-----|
| **RAG Scoping** | File ID passed through entire chain | Each chat session limited to 1 file's embeddings |
| **Quality Gates** | Similarity threshold (0.6) + avg_score check (0.55) | Prevent LLM from using low-relevance chunks |
| **System Prompts** | 2 prompts combined (CG rules + strict policy) | Layered defense against general knowledge |
| **Language Control** | French enforced in system prompt | Matches document language |
| **Context Format** | Chunks marked with score & source | LLM knows relevance + can cite accurately |
| **No Context Fallback** | Empty context passes just query | Forces exact "not found" response via system prompt |
| **Optimization** | Encode query in Python only | Avoid redundant model loads |
| **Separation** | Python for ML, Node.js for orchestration | Best tool for each job |

---

## TIMING BREAKDOWN (Typical Request)

```
Frontend: 50ms
  - Serialization
  - HTTP POST

Backend: 2000ms
  - Request parsing: 10ms
  - RAG check: 20ms
  - Python spawn + encode: 800ms (slow - LLM download/CUDA)
  - Embedding search: 100ms
  - Response parse: 10ms
  - System prompt prep: 5ms
  - NVIDIA API call: 1000ms (network + LLM generation)
  - Response extract: 5ms

Frontend: 50ms
  - Response parse
  - UI update
  - Message store

TOTAL: ~2100ms (2.1 seconds)
```

---

## FAILURE MODES & RECOVERY

| Failure | Behavior | Recovery |
|---------|----------|----------|
| File not embedded | RAG returns 0 chunks | LLM gets just query + system prompt → "not found" response |
| Low similarity | avg_score < 0.55 | No context passed → LLM forced to say "not found" |
| Python crash | ragError caught | contextString = "" → LLM without context |
| NVIDIA API down | Error caught → 500 response | Frontend shows error "Failed to get response" |
| Invalid request | 400 error immediately | No RAG attempted |

---

## SECURITY & COMPLIANCE

✓ **Input Validation:** Message must be string and non-empty  
✓ **API Key Security:** NVIDIA API key in env var, never logged  
✓ **RAG Scope:** File ID prevents cross-file data leakage  
✓ **System Prompts:** Prevent prompt injection + jailbreaks  
✓ **Context Only:** No general knowledge in LLM responses  
✓ **Audit Trail:** Every step logged with request ID  

---

## MONITORING POINTS

```
Key metrics to monitor:

1. [CHAT-EXTERNAL] Processing time (should be < 5s)
2. [RAG] avg_score (should be > 0.55 for good matches)
3. [RAG] chunks_retrieved (should be 1-5 typically)
4. [NVIDIA] Response content length (should be > 100 chars)
5. Error rates by handler

Alerts if:
- Processing time > 10s (backend slow)
- avg_score < 0.4 (low relevance results)
- chunks_retrieved = 0 (no embeddings found)
- Error rate > 5%
```
