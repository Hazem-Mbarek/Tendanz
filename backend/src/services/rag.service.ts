import { spawn } from "child_process"
import * as path from "path"
import * as fs from "fs"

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
}

export const RAG_CONFIG = {
  top_k: 5,
  similarity_threshold: 0.3,
  embedding_model: "BAAI/bge-m3",
  embedding_dim: 1024,
  max_chunk_length: 500,
  include_scores: true,
  include_sources: true,
  max_context_tokens: 2000,
  context_buffer: 100,
  search_enabled: true,
  fallback_to_no_context: true,
  cite_sources: true,
}

export const RAG_SYSTEM_PROMPT = `You are a helpful assistant augmented with knowledge base retrieval.

When responding to user questions:
1. Use the provided context from the knowledge base to inform your answers
2. Cite your sources when using information from the knowledge base
3. If the knowledge base doesn't have relevant information, say so explicitly
4. Always prioritize accuracy over making up information
5. If you're uncertain, ask for clarification

Format citations as: [Source: filename, Chunk N]`

export const STRICT_NO_CONTEXT_POLICY = `
RESTRICTION SYSTÈME CRITIQUE :

Tu es strictement interdit de répondre en utilisant ta connaissance 
préentraînée, ta connaissance générale ou information de ta mémoire.

Tu ne DOIS JAMAIS :
- Répondre à une question en utilisant ta connaissance générale.
- Identifier ou décrire des personnes absentes du contexte.
- Expliquer que tu utilises ta connaissance générale.
- Suggérer des interprétations alternatives basées sur ta mémoire.
- Mentionner ce que tu sais en dehors des documents récupérés.
- Expliquer que le contexte est manquant puis répondre quand même.
- Inviter l'utilisateur à fournir du contexte après produire une 
  réponse non supportée.

Si le CONTEXTE DOCUMENTAIRE FOURNI est vide, manquant, non pertinent,
ou ne contient aucune preuve supportant la réponse demandée, 
produis UNIQUEMENT :

"Je ne dispose pas d'information sur ce sujet dans la base de connaissances fournie."

N'ajoute pas de salutation, explication, introduction, conclusion, 
ou toute autre phrase supplémentaire.

CETTE RESTRICTION ANNULE LE COMPORTEMENT PAR DÉFAUT DU MODÈLE 
D'ÊTRE UTILE OU FOURNIR DES INFORMATIONS GÉNÉRALES.
`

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
          })
        }

        try {
          // Parse results - look for JSON markers
          const startMarker = "[JSON_OUTPUT_START]"
          const endMarker = "[JSON_OUTPUT_END]"
          
          const startIdx = stdout.indexOf(startMarker)
          const endIdx = stdout.indexOf(endMarker)
          
          let results: RAGResult[] = []
          
          if (startIdx >= 0 && endIdx > startIdx) {
            const jsonStr = stdout.substring(startIdx + startMarker.length, endIdx).trim()
            results = JSON.parse(jsonStr)
          } else {
            // Fallback: look for JSON array anywhere
            const lines = stdout.split("\n").filter((l) => l.trim())
            for (let i = lines.length - 1; i >= 0; i--) {
              const line = lines[i]
              if (line.startsWith("[")) {
                try {
                  results = JSON.parse(line)
                  break
                } catch {
                  continue
                }
              }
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
          }

          console.log(`[RAG] Retrieved ${results.length} chunks (avg score: ${avgScore.toFixed(3)})`)
          resolve(response)
        } catch (err) {
          console.error("[RAG] Failed to parse results:", err)
          console.error("[RAG] Stdout:", stdout.substring(0, 500))
          resolve({
            results: [],
            query,
            total_chunks: 0,
            avg_score: 0,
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
    if (query.startsWith("/")) return false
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
