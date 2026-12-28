import { spawn } from "child_process"
import * as path from "path"
import * as fs from "fs"
import { RAG_CONFIG, RAG_SYSTEM_PROMPT } from "./rag_config"

export interface RAGResult {
  text: string
  score: number
  metadata: any
  file_id: string
  chunk_index: number
}

export interface RAGResponse {
  results: RAGResult[]
  query: string
  total_chunks: number
  avg_score: number
  system_prompt: string
}

/**
 * RAG Service - Orchestrates query encoding and embedding retrieval
 */
export class RAGService {
  private ingestDir: string

  constructor() {
    this.ingestDir = path.resolve(__dirname, "../../..", "ingest")
  }

  /**
   * Retrieve relevant chunks for a query
   */
  async retrieve(
    query: string,
    fileId?: string,
    topK?: number
  ): Promise<RAGResponse> {
    return new Promise((resolve, reject) => {
      const retrievalScript = path.join(this.ingestDir, "rag", "retrieval.py")

      if (!fs.existsSync(retrievalScript)) {
        console.warn("[RAG] Retrieval script not found, skipping RAG")
        return resolve({
          results: [],
          query,
          total_chunks: 0,
          avg_score: 0,
          system_prompt: RAG_SYSTEM_PROMPT,
        })
      }

      console.log(`[RAG] Searching: "${query}"`)

      // Build command
      const args = [retrievalScript, query]
      if (fileId) args.push(fileId)
      if (topK) args.push(String(topK))

      const proc = spawn("python", args, {
        cwd: this.ingestDir,
      })

      let stdout = ""
      let stderr = ""

      proc.stdout?.on("data", (data: Buffer) => {
        stdout += data.toString()
      })

      proc.stderr?.on("data", (data: Buffer) => {
        stderr += data.toString()
        console.log("[RAG-LOG]", data.toString().trim())
      })

      proc.on("close", (code: number) => {
        if (code !== 0) {
          console.error("[RAG] Retrieval failed:", stderr)
          return resolve({
            results: [],
            query,
            total_chunks: 0,
            avg_score: 0,
            system_prompt: RAG_SYSTEM_PROMPT,
          })
        }

        try {
          // Parse results - last JSON object in stdout
          const lines = stdout.split("\n").filter((l) => l.trim())
          let results: RAGResult[] = []

          // Find JSON array in output
          for (let i = lines.length - 1; i >= 0; i--) {
            const line = lines[i]
            if (line.startsWith("[")) {
              results = JSON.parse(line)
              break
            }
          }

          // Calculate average score
          const avgScore =
            results.length > 0
              ? results.reduce((sum, r) => sum + r.score, 0) / results.length
              : 0

          const response: RAGResponse = {
            results,
            query,
            total_chunks: results.length,
            avg_score: avgScore,
            system_prompt: RAG_SYSTEM_PROMPT,
          }

          console.log(`[RAG] Retrieved ${results.length} chunks (avg score: ${avgScore.toFixed(3)})`)
          resolve(response)
        } catch (err) {
          console.error("[RAG] Failed to parse results:", err)
          resolve({
            results: [],
            query,
            total_chunks: 0,
            avg_score: 0,
            system_prompt: RAG_SYSTEM_PROMPT,
          })
        }
      })

      proc.on("error", (err: any) => {
        console.error("[RAG] Process error:", err)
        resolve({
          results: [],
          query,
          total_chunks: 0,
          avg_score: 0,
          system_prompt: RAG_SYSTEM_PROMPT,
        })
      })
    })
  }

  /**
   * Format retrieval results as context for LLM
   */
  formatContext(response: RAGResponse): string {
    if (response.results.length === 0) {
      return "No relevant context found in knowledge base."
    }

    let context = "## Knowledge Base Context\n\n"

    response.results.forEach((result, idx) => {
      const scoreLabel = this.scoreToLabel(result.score)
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
  private scoreToLabel(score: number): string {
    if (score >= 0.9) return "Exact match"
    if (score >= 0.7) return "Very similar"
    if (score >= 0.5) return "Similar"
    if (score >= 0.3) return "Related"
    return "Minimal relevance"
  }

  /**
   * Check if RAG should be used for this query
   */
  shouldUseRAG(query: string): boolean {
    // Skip RAG for very short queries or commands
    if (query.length < 5) return false
    if (query.startsWith("/")) return false // Skip slash commands
    return true
  }

  /**
   * Get RAG configuration
   */
  getConfig() {
    return RAG_CONFIG
  }
}

export const ragService = new RAGService()
