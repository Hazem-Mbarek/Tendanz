import express from "express"
import cors from "cors"
import { config } from "./config"
import chatRoutes from "./routes/chat.routes"
import externalChatRoutes from "./routes/external-chat.routes"
import knowledgeRoutes from "./routes/knowledge.routes"
import chunkingRoutes from "./routes/chunking.routes"
import { initializeApp } from "./initialization"

const app = express()

// Initialize app on startup
initializeApp().catch((err) => {
  console.error("[SERVER] Initialization error:", err)
  // Don't fail server startup
})

// Middleware
console.log("[SERVER] Setting up middleware...")
app.use(express.json())

// Determine correct frontend URL
const frontendUrl = config.frontend.url
console.log(`[SERVER] Configuring CORS for frontend: ${frontendUrl}`)

app.use(
  cors({
    origin: true, // Allow all origins in development
    credentials: true,
    methods: ["GET", "POST", "PUT", "DELETE", "OPTIONS"],
    allowedHeaders: ["Content-Type", "Authorization"],
  })
)
console.log(`[SERVER] CORS configured`)

// Health check
app.get("/health", (req, res) => {
  console.log("[HEALTH] Health check requested")
  res.json({ status: "ok", timestamp: new Date().toISOString() })
})

// Routes
console.log("[SERVER] Registering routes...")
app.use("/api/chat", chatRoutes)
app.use("/api/chat/external", externalChatRoutes)
app.use("/api/knowledge", knowledgeRoutes)
app.use("/api/chunking", chunkingRoutes)

// 404 handler
app.use((req, res) => {
  console.warn(`[SERVER] 404 - Route not found: ${req.method} ${req.path}`)
  res.status(404).json({
    success: false,
    error: "Route not found",
  })
})

// Error handler
app.use((err: any, req: express.Request, res: express.Response, next: express.NextFunction) => {
  console.error("[SERVER] Unhandled error:", err)
  res.status(500).json({
    success: false,
    error: "Internal server error",
  })
})

const port = config.port

// Start server immediately
app.listen(port, () => {
  console.log(`\n${"=".repeat(60)}`)
  console.log(`🚀 LogHub Backend running on http://localhost:${port}`)
  console.log(`📝 Environment: ${config.nodeEnv}`)
  console.log(`🔌 NVIDIA Model: ${config.nvidia.model}`)
  console.log(`🌐 Frontend URL: ${config.frontend.url}`)
  console.log(`${"=".repeat(60)}\n`)
})
