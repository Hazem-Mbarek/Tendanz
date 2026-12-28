import { spawn } from "child_process"
import * as path from "path"
import * as fs from "fs"

/**
 * Initialize the application on startup.
 * - Load existing embeddings into Qdrant
 * - Set up required directories
 */

export async function initializeApp(): Promise<void> {
  console.log("[INIT] Starting application initialization...")

  try {
    // Create required directories
    const dirs = [
      "data/knowledge",
      "data/chunks",
      "pipeline/2_extraction/outputs",
      "pipeline/3_hierarchy/outputs",
      "pipeline/6_chunks/outputs",
      "pipeline/7_embeddings/outputs",
    ]

    for (const dir of dirs) {
      const dirPath = path.resolve(__dirname, "../..", dir)
      if (!fs.existsSync(dirPath)) {
        fs.mkdirSync(dirPath, { recursive: true })
        console.log(`[INIT] Created directory: ${dir}`)
      }
    }

    // Load existing embeddings into Qdrant
    await loadEmbeddingsToQdrant()

    console.log("[INIT] Application initialization complete ✓\n")
  } catch (error) {
    console.error("[INIT] Initialization error:", error)
    // Don't fail startup if initialization fails
  }
}

/**
 * Load existing embeddings from pipeline outputs into Qdrant.
 * This runs the Python script that populates Qdrant with pre-existing embeddings.
 */
async function loadEmbeddingsToQdrant(): Promise<void> {
  return new Promise((resolve, reject) => {
    const backendDir = path.resolve(__dirname, "../..")
    const scriptPath = path.join(backendDir, "../ingest/load_existing_embeddings.py")

    // Check if script exists
    if (!fs.existsSync(scriptPath)) {
      console.log("[INIT] Embedding loader script not found, skipping...")
      resolve()
      return
    }

    console.log("[INIT] Loading existing embeddings into Qdrant...")

    const proc = spawn("python", [scriptPath], {
      cwd: backendDir,
      stdio: "pipe",
    })

    let stdout = ""
    let stderr = ""

    proc.stdout?.on("data", (data: Buffer) => {
      const output = data.toString()
      stdout += output
      console.log(output)
    })

    proc.stderr?.on("data", (data: Buffer) => {
      const output = data.toString()
      stderr += output
      console.log("[INIT-ERR]", output)
    })

    proc.on("close", (code: number) => {
      if (code === 0 || code === null) {
        console.log("[INIT] Embeddings loaded successfully ✓")
        resolve()
      } else {
        console.warn(`[INIT] Warning: Embedding loader exited with code ${code}`)
        // Don't fail on initialization error
        resolve()
      }
    })

    proc.on("error", (err: any) => {
      console.warn("[INIT] Warning: Could not run embedding loader:", err.message)
      // Don't fail on initialization error
      resolve()
    })
  })
}
