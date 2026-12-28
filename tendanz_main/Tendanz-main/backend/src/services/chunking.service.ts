/**
 * Chunking Service
 * Integrates hierarchical PDF chunking with the extraction pipeline
 */

import { spawn } from "child_process"
import * as path from "path"
import * as fs from "fs"

export interface ChunkingProgress {
  fileId: string
  status: "pending" | "chunking" | "complete" | "failed"
  progress: number
  currentStep: string
  message: string
  error?: string
}

export interface ChunkedDocument {
  chunk_id: string
  breadcrumb: string
  text: string
  type: "text" | "table" | "definition" | "exclusion"
  token_count: number
  page_start: number
  page_end: number
  tokenizer_model: string
}

class ChunkingService {
  private chunkingProgress = new Map<string, ChunkingProgress>()

  /**
   * Start chunking process for extracted PDF
   */
  async startChunking(
    pdfPath: string,
    productType: string = "auto",
    onProgress?: (progress: number, step: string) => void
  ): Promise<{ success: boolean; message: string; outputFile?: string; error?: string }> {
    try {
      const fileName = path.basename(pdfPath, ".pdf")
      console.log(`[CHUNKING] Starting chunking for: ${fileName}`)

      // Initialize progress
      this.chunkingProgress.set(fileName, {
        fileId: fileName,
        status: "chunking",
        progress: 5,
        currentStep: "Initializing chunking",
        message: "Starting hierarchical chunking process",
      })
      onProgress?.(5, "Initializing chunking")

      // Run Python chunking pipeline with progress callback
      const result = await this.runChunkingPipeline(
        pdfPath,
        productType,
        (progress: number, step: string) => {
          this.chunkingProgress.set(fileName, {
            fileId: fileName,
            status: progress === 100 ? "complete" : "chunking",
            progress,
            currentStep: step,
            message: step,
          })
          onProgress?.(progress, step)
        }
      )

      if (result.success) {
        this.chunkingProgress.set(fileName, {
          fileId: fileName,
          status: "complete",
          progress: 100,
          currentStep: "Complete",
          message: `Successfully generated ${result.chunkCount} chunks`,
        })
        onProgress?.(100, `Complete: ${result.chunkCount} chunks generated`)

        return {
          success: true,
          message: `Chunking complete: ${result.chunkCount} chunks generated`,
          outputFile: result.outputFile,
        }
      } else {
        this.chunkingProgress.set(fileName, {
          fileId: fileName,
          status: "failed",
          progress: 0,
          currentStep: "Error",
          message: result.error || "Unknown error",
          error: result.error,
        })

        return {
          success: false,
          message: "Chunking failed",
          error: result.error,
        }
      }
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error)
      console.error("[CHUNKING] Error starting chunking:", errorMsg)

      return {
        success: false,
        message: "Chunking failed",
        error: errorMsg,
      }
    }
  }

  /**
   * Get chunking progress
   */
  getProgress(fileId: string): ChunkingProgress | null {
    return this.chunkingProgress.get(fileId) || null
  }

  /**
   * Load chunks from file
   */
  async loadChunks(chunkFilePath: string): Promise<ChunkedDocument[]> {
    try {
      if (!fs.existsSync(chunkFilePath)) {
        throw new Error(`Chunk file not found: ${chunkFilePath}`)
      }

      const content = fs.readFileSync(chunkFilePath, "utf-8")
      const lines = content.trim().split("\n")
      const chunks: ChunkedDocument[] = []

      for (const line of lines) {
        if (line.trim()) {
          try {
            chunks.push(JSON.parse(line))
          } catch (e) {
            console.warn("[CHUNKING] Failed to parse chunk line:", e)
          }
        }
      }

      return chunks
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : String(error)
      console.error("[CHUNKING] Error loading chunks:", errorMsg)
      throw error
    }
  }

  /**
   * Run the Python chunking pipeline
   */
  private runChunkingPipeline(
    pdfPath: string,
    productType: string,
    onProgress?: (progress: number, step: string) => void
  ): Promise<{
    success: boolean
    chunkCount?: number
    outputFile?: string
    error?: string
  }> {
    return new Promise((resolve) => {
      const fileName = path.basename(pdfPath, ".pdf")

      // Build path to chunking script
      const backendDir = path.resolve(__dirname, "../..")
      const chunkingScript = path.join(
        backendDir,
        "../ingest/run_single_pdf.py"
      )

      console.log(`[CHUNKING] Running: python ${chunkingScript} ${pdfPath} ${productType}`)

      // Set environment variables for Python process
      const env = { ...process.env }
      
      // Import config to get LLM settings
      const { config } = require("../config")
      if (config.pdfProcessing.useLlmHierarchy) {
        env["USE_LLM_HIERARCHY"] = "true"
        env["LLM_CONFIDENCE_THRESHOLD"] = config.pdfProcessing.llmConfidenceThreshold.toString()
        env["LLM_BATCH_SIZE"] = config.pdfProcessing.llmBatchSize.toString()
        env["NVIDIA_API_KEY"] = config.nvidia.apiKey
        env["NVIDIA_API_BASE"] = config.nvidia.baseUrl
        console.log("[CHUNKING] LLM hierarchy resolution enabled")
      }

      const pythonProcess = spawn("python", [chunkingScript, pdfPath, productType], {
        cwd: path.dirname(backendDir),
        env: env,
        timeout: 1800000, // 30 minute timeout for large PDFs
      })

      let stdout = ""
      let stderr = ""

      pythonProcess.stdout?.on("data", (data) => {
        const output = data.toString()
        stdout += output
        console.log("[CHUNKING-STDOUT]", output)

        // Update progress based on output
        if (output.includes("RUNNING FULL PIPELINE")) {
          onProgress?.(10, "Starting chunking pipeline")
          this.updateProgress(fileName, 10, "Starting chunking pipeline")
        } else if (output.includes("Parsing PDF")) {
          onProgress?.(20, "Parsing PDF with Docling")
          this.updateProgress(fileName, 20, "Parsing PDF with Docling")
        } else if (output.includes("Cleaning")) {
          onProgress?.(30, "Cleaning elements")
          this.updateProgress(fileName, 30, "Cleaning elements")
        } else if (output.includes("Building structure")) {
          onProgress?.(40, "Building document structure")
          this.updateProgress(fileName, 40, "Building document structure")
        } else if (output.includes("Creating hierarchical chunks")) {
          onProgress?.(50, "Creating hierarchical chunks")
          this.updateProgress(fileName, 50, "Creating hierarchical chunks")
        } else if (output.includes("Merging chunks")) {
          onProgress?.(65, "Merging chunks with same breadcrumb")
          this.updateProgress(fileName, 65, "Merging chunks with same breadcrumb")
        } else if (output.includes("Post-processing")) {
          onProgress?.(80, "Post-processing chunks")
          this.updateProgress(fileName, 80, "Post-processing chunks")
        } else if (output.includes("Saving results")) {
          onProgress?.(90, "Saving results")
          this.updateProgress(fileName, 90, "Saving results")
        }
      })

      pythonProcess.stderr?.on("data", (data) => {
        const output = data.toString()
        stderr += output
        console.log("[CHUNKING-STDERR]", output)
      })

      pythonProcess.on("close", (code) => {
        if (code === 0) {
          console.log("[CHUNKING] Pipeline completed successfully")

          // Extract chunk count from output
          const chunkMatch = stdout.match(/Total chunks: (\d+)/)
          const chunkCount = chunkMatch ? parseInt(chunkMatch[1]) : 0

          // Output file will be named after PDF file
          const outputFile = path.join(
            backendDir,
            "../data/chunks",
            `${fileName}_chunks.jsonl`
          )

          onProgress?.(100, `Complete: ${chunkCount} chunks generated`)
          this.updateProgress(fileName, 100, `Complete: ${chunkCount} chunks generated`)

          resolve({
            success: true,
            chunkCount,
            outputFile,
          })
        } else {
          console.error("[CHUNKING] Pipeline failed with code:", code)
          const errorMsg = `Chunking process exited with code ${code}: ${stderr}`
          onProgress?.(0, `Failed: ${errorMsg}`)
          this.updateProgress(fileName, 0, `Failed: ${errorMsg}`)
          resolve({
            success: false,
            error: errorMsg,
          })
        }
      })

      pythonProcess.on("error", (error) => {
        console.error("[CHUNKING] Failed to start chunking process:", error)
        onProgress?.(0, `Error: ${error.message}`)
        this.updateProgress(fileName, 0, `Error: ${error.message}`)
        resolve({
          success: false,
          error: error.message,
        })
      })
    })
  }

  private updateProgress(fileId: string, progress: number, step: string) {
    const current = this.chunkingProgress.get(fileId)
    if (current) {
      this.chunkingProgress.set(fileId, {
        ...current,
        progress,
        currentStep: step,
        message: step,
      })
    }
  }
}

export const chunkingService = new ChunkingService()
