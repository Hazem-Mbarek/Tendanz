import { spawn } from "child_process"
import * as path from "path"

export interface QdrantResult {
  text: string
  score: number
  metadata: any
  file_id: string
  chunk_index: number
}

export interface QdrantResponse {
  results: QdrantResult[]
  file_id: string
  total_chunks: number
  avg_score: number
}

/**
 * Qdrant Service - Manages vector embeddings and search
 * Handles query encoding, embeddings loading, and similarity search via Qdrant
 */
export class QdrantService {
  private ingestDir: string

  constructor() {
    this.ingestDir = path.resolve(__dirname, "../../..", "ingest")
  }

  /**
   * Load embeddings from JSONL file into Qdrant for a specific file
   * Idempotent: Safe to call multiple times for same file
   */
  async loadEmbeddings(fileId: string): Promise<number> {
    return new Promise((resolve, reject) => {
      const script = path.join(this.ingestDir, "load_embeddings_to_qdrant.py")

      console.log(`[QDRANT] Loading embeddings for file: ${fileId}`)

      const proc = spawn("python", [script, fileId], {
        cwd: this.ingestDir,
      })

      let stdout = ""
      let stderr = ""

      proc.stdout?.on("data", (data: Buffer) => {
        stdout += data.toString()
      })

      proc.stderr?.on("data", (data: Buffer) => {
        stderr += data.toString()
        console.log("[QDRANT-LOG]", data.toString().trim())
      })

      proc.on("close", (code: number) => {
        if (code !== 0) {
          console.error("[QDRANT] Load failed with code", code)
          console.error("[QDRANT] Stderr:", stderr)
          reject(new Error(`Failed to load embeddings for ${fileId}`))
          return
        }

        try {
          // Parse LOADED:N marker
          const match = stdout.match(/LOADED:(\d+)/)
          const count = match ? parseInt(match[1], 10) : 0

          if (count === 0) {
            console.warn(`[QDRANT] No embeddings loaded for ${fileId}`)
          } else {
            console.log(`[QDRANT] ✓ Loaded ${count} embeddings for ${fileId}`)
          }

          resolve(count)
        } catch (err) {
          console.error("[QDRANT] Failed to parse load response:", err)
          reject(err)
        }
      })

      proc.on("error", (err: any) => {
        console.error("[QDRANT] Process error:", err)
        reject(err)
      })
    })
  }

  /**
   * Encode a query text to 1024-dim vector
   */
  async encodeQuery(query: string): Promise<number[]> {
    return new Promise((resolve, reject) => {
      const script = path.join(this.ingestDir, "encode_query.py")

      console.log(`[QDRANT] Encoding query: "${query.substring(0, 50)}..."`)

      const proc = spawn("python", [script, query], {
        cwd: this.ingestDir,
      })

      let stdout = ""
      let stderr = ""

      proc.stdout?.on("data", (data: Buffer) => {
        stdout += data.toString()
      })

      proc.stderr?.on("data", (data: Buffer) => {
        stderr += data.toString()
        console.log("[QDRANT-ENCODE-LOG]", data.toString().trim())
      })

      proc.on("close", (code: number) => {
        if (code !== 0) {
          console.error("[QDRANT] Encoding failed with code", code)
          console.error("[QDRANT] Stdout excerpt:", stdout.substring(0, 200))
          console.error("[QDRANT] Stderr:", stderr)
          reject(new Error("Failed to encode query"))
          return
        }

        try {
          // Parse ENCODING markers
          const startMarker = "[ENCODING_START]"
          const endMarker = "[ENCODING_END]"

          const startIdx = stdout.indexOf(startMarker)
          const endIdx = stdout.indexOf(endMarker)

          if (startIdx < 0 || endIdx <= startIdx) {
            throw new Error("Encoding markers not found in output")
          }

          const jsonStr = stdout
            .substring(startIdx + startMarker.length, endIdx)
            .trim()
          const vector = JSON.parse(jsonStr)

          if (!Array.isArray(vector) || vector.length !== 1024) {
            throw new Error(
              `Invalid vector dimension: ${vector.length} (expected 1024)`
            )
          }

          console.log(`[QDRANT] ✓ Query encoded to 1024-dim vector`)
          resolve(vector)
        } catch (err) {
          console.error("[QDRANT] Failed to parse encoding response:", err)
          reject(err)
        }
      })

      proc.on("error", (err: any) => {
        console.error("[QDRANT] Encoding process error:", err)
        reject(err)
      })
    })
  }

  /**
   * Search Qdrant collection for a file
   */
  async search(
    fileId: string,
    queryVector: number[],
    topK: number = 5,
    threshold: number = 0.6
  ): Promise<QdrantResponse> {
    return new Promise((resolve, reject) => {
      const script = path.join(this.ingestDir, "search_qdrant.py")

      console.log(
        `[QDRANT] Searching collection: ${fileId} (top_k: ${topK}, threshold: ${threshold})`
      )

      // Validate query vector
      if (!Array.isArray(queryVector) || queryVector.length !== 1024) {
        console.error(
          `[QDRANT] Invalid query vector dimension: ${queryVector.length}`
        )
        reject(new Error("Invalid query vector dimension"))
        return
      }

      const proc = spawn("python", [
        script,
        fileId,
        JSON.stringify(queryVector),
        String(topK),
        String(threshold),
      ], {
        cwd: this.ingestDir,
      })

      let stdout = ""
      let stderr = ""

      proc.stdout?.on("data", (data: Buffer) => {
        stdout += data.toString()
      })

      proc.stderr?.on("data", (data: Buffer) => {
        stderr += data.toString()
        console.log("[QDRANT-SEARCH-LOG]", data.toString().trim())
      })

      proc.on("close", (code: number) => {
        if (code !== 0) {
          console.error("[QDRANT] Search failed with code", code)
          console.error("[QDRANT] Stderr:", stderr)
          // Graceful degradation: return empty results instead of rejecting
          return resolve({
            results: [],
            file_id: fileId,
            total_chunks: 0,
            avg_score: 0,
          })
        }

        try {
          // Parse RESULTS markers
          const startMarker = "[RESULTS_START]"
          const endMarker = "[RESULTS_END]"

          const startIdx = stdout.indexOf(startMarker)
          const endIdx = stdout.indexOf(endMarker)

          let results: QdrantResult[] = []

          if (startIdx >= 0 && endIdx > startIdx) {
            const jsonStr = stdout
              .substring(startIdx + startMarker.length, endIdx)
              .trim()
            results = JSON.parse(jsonStr)
          }

          // Calculate average score
          const avgScore =
            results.length > 0
              ? results.reduce((sum, r) => sum + r.score, 0) / results.length
              : 0

          console.log(
            `[QDRANT] ✓ Found ${results.length} results (avg score: ${avgScore.toFixed(3)})`
          )

          resolve({
            results,
            file_id: fileId,
            total_chunks: results.length,
            avg_score: avgScore,
          })
        } catch (err) {
          console.error("[QDRANT] Failed to parse search response:", err)
          console.error(
            "[QDRANT] Stdout excerpt:",
            stdout.substring(0, 500)
          )
          // Graceful degradation
          resolve({
            results: [],
            file_id: fileId,
            total_chunks: 0,
            avg_score: 0,
          })
        }
      })

      proc.on("error", (err: any) => {
        console.error("[QDRANT] Search process error:", err)
        reject(err)
      })
    })
  }
}

export const qdrantService = new QdrantService()
