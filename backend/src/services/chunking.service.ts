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

      // Build path to new pipeline integration script (not old pipeline)
      const backendDir = path.resolve(__dirname, "../..")
      const pipelineScript = path.join(
        backendDir,
        "../ingest/pipeline_integration.py"
      )

      console.log(`[CHUNKING] Running: python ${pipelineScript} ${pdfPath} ${productType}`)

      const pythonProcess = spawn("python", [pipelineScript, pdfPath, productType], {
        cwd: path.dirname(backendDir),
        timeout: 1800000, // 30 minute timeout for large PDFs
      })

      let stdout = ""
      let stderr = ""

      pythonProcess.stdout?.on("data", (data) => {
        const output = data.toString()
        stdout += output
        
        // Try to parse JSON status messages from pipeline_integration.py
        try {
          const lines = output.split('\n')
          for (const line of lines) {
            if (line.trim().startsWith('{')) {
              const status = JSON.parse(line)
              
              if (status.status && status.progress !== undefined) {
                console.log("[CHUNKING-STATUS]", status)
                onProgress?.(status.progress, status.message)
                this.updateProgress(fileName, status.progress, status.message)
              }
            }
          }
        } catch (e) {
          // Not JSON output, just log it
          console.log("[CHUNKING-STDOUT]", output)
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

          // Try to extract stats from last status message
          let chunkCount = 0
          try {
            const lines = stdout.split('\n')
            for (let i = lines.length - 1; i >= 0; i--) {
              if (lines[i].trim().startsWith('{')) {
                const status = JSON.parse(lines[i])
                if (status.stats?.chunk_count) {
                  chunkCount = status.stats.chunk_count
                  break
                }
              }
            }
          } catch (e) {
            // Couldn't parse, extract from text
            const chunkMatch = stdout.match(/chunk_count['":][\s]*(\d+)/)
            chunkCount = chunkMatch ? parseInt(chunkMatch[1]) : 0
          }

          // Output file will be named after PDF file
          const outputFile = path.join(
            backendDir,
            "../data/chunks",
            `${fileName}.jsonl`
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
