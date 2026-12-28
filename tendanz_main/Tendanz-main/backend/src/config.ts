import dotenv from "dotenv"
import path from "path"

const envPath = path.resolve(__dirname, "../.env")
console.log(`[CONFIG] Loading .env from: ${envPath}`)
dotenv.config({ path: envPath })

export const config = {
  port: process.env.PORT || 5000,
  nodeEnv: process.env.NODE_ENV || "development",
  nvidia: {
    apiKey: process.env.NVIDIA_API_KEY,
    baseUrl: process.env.NVIDIA_BASE_URL || "https://integrate.api.nvidia.com/v1",
    model: process.env.NVIDIA_MODEL || "nvidia/nemotron-3-ultra-550b-a55b",
  },
  frontend: {
    url: process.env.FRONTEND_URL || "http://localhost:3000",
  },
  pdfProcessing: {
    useLlmHierarchy: process.env.USE_LLM_HIERARCHY === "true",
    llmConfidenceThreshold: parseFloat(process.env.LLM_CONFIDENCE_THRESHOLD || "0.7"),
    llmBatchSize: parseInt(process.env.LLM_BATCH_SIZE || "15"),
  },
}

// Log configuration (without exposing full API key)
console.log("[CONFIG] Environment variables loaded:")
console.log(`  - PORT: ${config.port}`)
console.log(`  - NODE_ENV: ${config.nodeEnv}`)
console.log(`  - NVIDIA_API_KEY: ${config.nvidia.apiKey ? "SET" : "MISSING"}`)
console.log(`  - NVIDIA_BASE_URL: ${config.nvidia.baseUrl}`)
console.log(`  - NVIDIA_MODEL: ${config.nvidia.model}`)
console.log(`  - FRONTEND_URL: ${config.frontend.url}`)
console.log(`  - USE_LLM_HIERARCHY: ${config.pdfProcessing.useLlmHierarchy}`)
console.log(`  - LLM_CONFIDENCE_THRESHOLD: ${config.pdfProcessing.llmConfidenceThreshold}`)
console.log(`  - LLM_BATCH_SIZE: ${config.pdfProcessing.llmBatchSize}`)

// Validate required config
if (!config.nvidia.apiKey) {
  throw new Error("NVIDIA_API_KEY is required in .env file")
}
