import express, { Router, Request, Response } from "express"
import { NVIDIAService } from "../services/nvidia.service"

const router = Router()

// Enable CORS preflight for all routes
router.options("*", (req, res) => {
  res.setHeader("Access-Control-Allow-Origin", "*")
  res.setHeader("Access-Control-Allow-Methods", "GET, POST, PUT, DELETE, OPTIONS")
  res.setHeader("Access-Control-Allow-Headers", "Content-Type, Authorization")
  res.setHeader("Access-Control-Max-Age", "3600")
  res.status(200).end()
})

interface ExternalChatRequest {
  message: string
}

interface ChatResponse {
  success: boolean
  message?: string
  error?: string
}

// POST /api/external-chat - Simple chat with LLM
router.post("/", async (req: Request<{}, {}, ExternalChatRequest>, res: Response<ChatResponse>) => {
  const requestId = `REQ-${Date.now()}-${Math.random().toString(36).substr(2, 9)}`
  const startTime = Date.now()
  
  try {
    // Set CORS headers
    res.setHeader("Access-Control-Allow-Origin", "*")
    res.setHeader("Access-Control-Allow-Methods", "POST, OPTIONS")
    res.setHeader("Access-Control-Allow-Headers", "Content-Type")

    console.log("\n" + "█".repeat(100))
    console.log(`[EXTERNAL-CHAT] [${requestId}] === INCOMING REQUEST ===`)
    console.log(`[EXTERNAL-CHAT] [${requestId}] Timestamp: ${new Date().toISOString()}`)

    const { message } = req.body

    console.log(`[EXTERNAL-CHAT] [${requestId}] Message: "${message}"`)
    console.log(`[EXTERNAL-CHAT] [${requestId}] Message length: ${message?.length || 0} chars`)

    if (!message || typeof message !== "string") {
      console.warn(`[EXTERNAL-CHAT] [${requestId}] ✗ Invalid message: missing or not string`)
      const duration = Date.now() - startTime
      console.warn(`[EXTERNAL-CHAT] [${requestId}] Response time: ${duration}ms`)
      return res.status(400).json({
        success: false,
        error: "Invalid request: message is required and must be a string",
      })
    }

    // Create NVIDIA service instance
    const nvidiaService = new NVIDIAService()
    
    console.log(`[EXTERNAL-CHAT] [${requestId}] → Sending to NVIDIA Nemotron 3 Ultra...`)
    
    // Send message directly to NVIDIA LLM
    const response = await nvidiaService.sendMessage(message.trim())
    
    const duration = Date.now() - startTime
    console.log(`[EXTERNAL-CHAT] [${requestId}] ✓ Response received: ${response.length} chars`)
    console.log(`[EXTERNAL-CHAT] [${requestId}] Processing time: ${duration}ms`)
    console.log(`[EXTERNAL-CHAT] [${requestId}] === RESPONSE SENT ===`)
    console.log("█".repeat(100) + "\n")

    return res.json({
      success: true,
      message: response,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    const duration = Date.now() - startTime
    
    console.error(`[EXTERNAL-CHAT] [${requestId}] ✗ ERROR OCCURRED`)
    console.error(`[EXTERNAL-CHAT] [${requestId}] Error message: ${errorMessage}`)
    console.error(`[EXTERNAL-CHAT] [${requestId}] Stack: ${error instanceof Error ? error.stack : "N/A"}`)
    console.error(`[EXTERNAL-CHAT] [${requestId}] Response time: ${duration}ms`)
    console.error("█".repeat(100) + "\n")

    return res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

export default router
