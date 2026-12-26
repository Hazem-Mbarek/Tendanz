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
    productType: string = "auto"
  ): Promise<{ success: boolean; message: string; outputFile?: string; error?: string }> {
    try {
      const fileName = path.basename(pdfPath, ".pdf")
      console.log(`[CHUNKING] Starting chunking for: ${fileName}`)

      // Initialize progress
      this.chunkingProgress.set(fileName, {
        fileId: fileName,
        status: "chunking",
        progress: 10,
        currentStep: "Initializing chunking",
        message: "Starting hierarchical chunking process",
      })

      // Run Python chunking pipeline
      const result = await this.runChunkingPipeline(pdfPath, productType)

      if (result.success) {
        this.chunkingProgress.set(fileName, {
          fileId: fileName,
          status: "complete",
          progress: 100,
          currentStep: "Complete",
          message: `Successfully generated ${result.chunkCount} chunks`,
        })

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
          message: result.error,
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
    productType: string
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
        "../ingest/run_all_pdfs.py"
      )

      console.log(`[CHUNKING] Running: python ${chunkingScript}`)

      const pythonProcess = spawn("python", [chunkingScript], {
        cwd: path.dirname(backendDir),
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
          this.updateProgress(fileName, 15, "Validating PDF")
        } else if (output.includes("Parsing PDF")) {
          this.updateProgress(fileName, 25, "Parsing PDF with Docling")
        } else if (output.includes("Cleaning")) {
          this.updateProgress(fileName, 35, "Cleaning elements")
        } else if (output.includes("Building structure")) {
          this.updateProgress(fileName, 45, "Building document structure")
        } else if (output.includes("Creating hierarchical chunks")) {
          this.updateProgress(fileName, 60, "Creating hierarchical chunks")
        } else if (output.includes("Merging chunks")) {
          this.updateProgress(fileName, 75, "Merging chunks with same breadcrumb")
        } else if (output.includes("Post-processing")) {
          this.updateProgress(fileName, 85, "Post-processing chunks")
        } else if (output.includes("RESULTS")) {
          this.updateProgress(fileName, 95, "Saving results")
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

          resolve({
            success: true,
            chunkCount,
            outputFile,
          })
        } else {
          console.error("[CHUNKING] Pipeline failed with code:", code)
          resolve({
            success: false,
            error: `Chunking process exited with code ${code}: ${stderr}`,
          })
        }
      })

      pythonProcess.on("error", (error) => {
        console.error("[CHUNKING] Failed to start chunking process:", error)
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
