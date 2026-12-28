import express, { Router, Request, Response } from "express"
import { NVIDIAService } from "../services/nvidia.service"

const router = Router()

interface ChatRequest {
  message: string
}

interface ChatResponse {
  success: boolean
  message?: string
  error?: string
}

// POST /api/chat/external - Simple chat with NVIDIA Nemotron
router.post("/external", async (req: Request<{}, {}, ChatRequest>, res: Response<ChatResponse>) => {
  const requestId = `REQ-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
  const startTime = Date.now()
  
  try {
    console.log(`[CHAT-EXTERNAL] [${requestId}] === INCOMING REQUEST ===`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Timestamp: ${new Date().toISOString()}`)

    const { message } = req.body

    console.log(`[CHAT-EXTERNAL] [${requestId}] Message: "${message}"`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Message length: ${message?.length || 0} chars`)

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
    
    console.log(`[CHAT-EXTERNAL] [${requestId}] → Sending to NVIDIA Nemotron 3 Ultra...`)
    
    // Send message directly to NVIDIA LLM
    const response = await nvidiaService.sendMessage(message.trim())
    
    const duration = Date.now() - startTime
    console.log(`[CHAT-EXTERNAL] [${requestId}] ✓ Response received: ${response.length} chars`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] Processing time: ${duration}ms`)
    console.log(`[CHAT-EXTERNAL] [${requestId}] === RESPONSE SENT ===`)

    return res.json({
      success: true,
      message: response,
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
