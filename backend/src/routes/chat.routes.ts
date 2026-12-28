import express, { Router, Request, Response } from "express"
import { NVIDIAService } from "../services/nvidia.service"
import { qdrantService } from "../services/qdrant.service"
import { RAG_SYSTEM_PROMPT, STRICT_NO_CONTEXT_POLICY } from "../services/rag.service"

const router = Router()

interface ChatRequest {
  message: string
  use_rag?: boolean
  file_id?: string
}

interface ChatResponse {
  success: boolean
  message?: string
  error?: string
  rag_context?: {
    chunks_retrieved: number
    avg_score: number
  }
}

/**
 * Format Qdrant search results as context for LLM
 */
function formatQdrantContext(response: any): string {
  if (!response.results || response.results.length === 0) {
    return "No relevant context found in knowledge base."
  }

  let context = "## Knowledge Base Context\n\n"

  response.results.forEach((result: any, idx: number) => {
    const scoreLabel = scoreToLabel(result.score)
    context += `### Result ${idx + 1} (${scoreLabel} - ${(result.score * 100).toFixed(0)}%)\n`
    context += `Source: ${result.file_id}, Chunk ${result.chunk_index}\n`
    context += `\n${result.text}\n\n`
    context += "---\n\n"
  })

  return context
}

/**
 * Convert score to human-readable label
 */
function scoreToLabel(score: number): string {
  if (score >= 0.9) return "Exact match"
  if (score >= 0.7) return "Very similar"
  if (score >= 0.5) return "Similar"
  if (score >= 0.3) return "Related"
  return "Minimal relevance"
}

// Router definition

// POST /api/chat/external - Chat with NVIDIA Nemotron + RAG context
router.post("/external", async (req: Request<{}, {}, ChatRequest>, res: Response<ChatResponse>) => {
  const requestId = `REQ-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
  const startTime = Date.now()
  
  try {
    console.log(`[CHAT-EXTERNAL] [${requestId}] === INCOMING REQUEST ===`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Timestamp: ${new Date().toISOString()}`)

    const { message, use_rag, file_id } = req.body
    const enableRag = use_rag !== false // Default to true

    console.log(`[CHAT-EXTERNAL] [${requestId}] Message: "${message}"`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Message length: ${message?.length || 0} chars`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] RAG enabled: ${enableRag}`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] File ID: ${file_id || 'all files'}`)

    if (!message || typeof message !== "string") {
      console.warn(`[CHAT-EXTERNAL] [${requestId}] ✗ Invalid message: missing or not string`)
      const duration = Date.now() - startTime
      console.warn(`[CHAT-EXTERNAL] [${requestId}] Response time: ${duration}ms`)
      return res.status(400).json({
        success: false,
        error: "Invalid request: message is required and must be a string",
      })
    }

    // Create NVIDIA service instance
    const nvidiaService = new NVIDIAService()
    
    let contextString = ""
    let ragInfo = { chunks_retrieved: 0, avg_score: 0 }

    // Retrieve context using Qdrant if enabled
    if (enableRag && message.length >= 5 && !message.startsWith("/")) {
      console.log(`[CHAT-EXTERNAL] [${requestId}] → Retrieving context via Qdrant...`)
      try {
        // Step 1: Load embeddings for file into Qdrant (idempotent)
        if (file_id) {
          console.log(`[CHAT-EXTERNAL] [${requestId}] → Loading embeddings for ${file_id}...`)
          try {
            const loadedCount = await qdrantService.loadEmbeddings(file_id)
            console.log(`[CHAT-EXTERNAL] [${requestId}] ✓ Embeddings loaded: ${loadedCount}`)
          } catch (loadError) {
            console.warn(`[CHAT-EXTERNAL] [${requestId}] ⚠ Failed to load embeddings:`, loadError)
            // Continue - search may still work if already loaded
          }
        }

        // Step 2: Encode query to 1024-dim vector
        console.log(`[CHAT-EXTERNAL] [${requestId}] → Encoding query...`)
        let queryVector: number[] = []
        try {
          queryVector = await qdrantService.encodeQuery(message)
          console.log(`[CHAT-EXTERNAL] [${requestId}] ✓ Query encoded`)
        } catch (encodeError) {
          console.warn(`[CHAT-EXTERNAL] [${requestId}] ⚠ Failed to encode query:`, encodeError)
          // Can't search without vector, skip RAG
          contextString = ""
          queryVector = []
        }

        // Step 3: Search Qdrant if we have a query vector
        if (queryVector.length === 1024 && file_id) {
          console.log(`[CHAT-EXTERNAL] [${requestId}] → Searching Qdrant...`)
          try {
            const qdrantResponse = await qdrantService.search(
              file_id,
              queryVector,
              5,      // top_k
              0.3     // threshold (lowered from 0.6 - real embeddings typically score 0.3-0.5)
            )

            console.log(`[CHAT-EXTERNAL] [${requestId}] Qdrant response:`, {
              results_count: qdrantResponse.results.length,
              avg_score: qdrantResponse.avg_score,
              file_id: qdrantResponse.file_id,
            })

            if (qdrantResponse.results.length > 0) {
              console.log(`[CHAT-EXTERNAL] [${requestId}] First result:`, {
                text: qdrantResponse.results[0].text.substring(0, 100),
                score: qdrantResponse.results[0].score,
              })
            }

            ragInfo = {
              chunks_retrieved: qdrantResponse.total_chunks,
              avg_score: qdrantResponse.avg_score,
            }

            if (qdrantResponse.results.length > 0) {
              // Check if results meet minimum quality threshold (0.35 for Qdrant cosine similarity)
              if (qdrantResponse.avg_score >= 0.35) {
                // Format context from Qdrant results
                contextString = formatQdrantContext(qdrantResponse)
                console.log(`[CHAT-EXTERNAL] [${requestId}] ✓ Retrieved ${qdrantResponse.total_chunks} chunks (avg score: ${qdrantResponse.avg_score.toFixed(3)})`)
              } else {
                console.log(`[CHAT-EXTERNAL] [${requestId}] ⚠ Results BELOW quality threshold (${qdrantResponse.avg_score.toFixed(3)} < 0.35) - NO CONTEXT PASSED`)
                contextString = ""
              }
            } else {
              console.log(`[CHAT-EXTERNAL] [${requestId}] ⚠ NO CHUNKS FOUND - NO CONTEXT PASSED`)
              contextString = ""
            }
          } catch (searchError) {
            console.warn(`[CHAT-EXTERNAL] [${requestId}] ⚠ Qdrant search failed:`, searchError)
            contextString = ""
          }
        } else if (!file_id) {
          console.log(`[CHAT-EXTERNAL] [${requestId}] ⚠ No file_id provided, skipping Qdrant search`)
          contextString = ""
        }
      } catch (qdrantError) {
        console.warn(`[CHAT-EXTERNAL] [${requestId}] ⚠ Qdrant retrieval failed:`, qdrantError)
        contextString = ""
      }
    }

    // Build final message with context
    let finalMessage = message
    if (contextString) {
      finalMessage = `${contextString}\n\n---QUESTION---\n${message}`
      console.log(`[CHAT-EXTERNAL] [${requestId}] → Message WITH context (${contextString.length} chars)`)
    } else {
      finalMessage = message
      console.log(`[CHAT-EXTERNAL] [${requestId}] → Message WITHOUT context (no good matches)`)
    }
    
    console.log(`[CHAT-EXTERNAL] [${requestId}] → Sending to NVIDIA with comprehensive insurance CG system prompt...`)
    
    // Combine both system prompts for maximum strictness
    const combinedSystemPrompt = `${RAG_SYSTEM_PROMPT}\n\n${STRICT_NO_CONTEXT_POLICY}`
    
    // Send message to NVIDIA LLM with comprehensive + strict system prompts
    const response = await nvidiaService.sendMessage(finalMessage.trim(), combinedSystemPrompt)
    
    const duration = Date.now() - startTime
    console.log(`[CHAT-EXTERNAL] [${requestId}] ✓ Response received: ${response.length} chars`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Processing time: ${duration}ms`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] === RESPONSE SENT ===`)

    return res.json({
      success: true,
      message: response,
      rag_context: enableRag ? ragInfo : undefined,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    const duration = Date.now() - startTime
    
    console.error(`[CHAT-EXTERNAL] [${requestId}] ✗ ERROR OCCURRED`)
    console.error(`[CHAT-EXTERNAL] [${requestId}] Error message: ${errorMessage}`)
    console.error(`[CHAT-EXTERNAL] [${requestId}] Stack: ${error instanceof Error ? error.stack : "N/A"}`)
    console.error(`[CHAT-EXTERNAL] [${requestId}] Response time: ${duration}ms`)

    return res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

export default router
