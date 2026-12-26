/**
 * Chunking Routes
 * API endpoints for hierarchical PDF chunking
 */

import express, { Router, Request, Response } from "express"
import * as path from "path"
import * as fs from "fs"
import { chunkingService, ChunkedDocument } from "../services/chunking.service"

const router = Router()

/**
 * POST /api/chunking/start - Start chunking process for a PDF
 * Body: { pdfPath: string, productType?: string }
 */
router.post("/start", async (req: Request, res: Response) => {
  try {
    const { pdfPath, productType = "auto" } = req.body

    if (!pdfPath) {
      return res.status(400).json({
        success: false,
        error: "Missing pdfPath parameter",
      })
    }

    console.log("[CHUNKING-API] Starting chunking for:", pdfPath)

    const result = await chunkingService.startChunking(pdfPath, productType)

    if (result.success) {
      res.json({
        success: true,
        message: result.message,
        outputFile: result.outputFile,
      })
    } else {
      res.status(500).json({
        success: false,
        error: result.error,
      })
    }
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[CHUNKING-API] Error starting chunking:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

/**
 * GET /api/chunking/progress/:fileId - Get chunking progress
 */
router.get("/progress/:fileId", (req: Request, res: Response) => {
  try {
    const { fileId } = req.params

    const progress = chunkingService.getProgress(fileId)

    if (progress) {
      res.json({
        success: true,
        ...progress,
      })
    } else {
      res.json({
        success: true,
        fileId,
        status: "pending",
        progress: 0,
        currentStep: "Not started",
        message: "Chunking has not been started",
      })
    }
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[CHUNKING-API] Error getting progress:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

/**
 * GET /api/chunking/chunks - Load chunks from file
 * Query: { file: string }
 */
router.get("/chunks", async (req: Request, res: Response) => {
  try {
    const { file } = req.query

    if (!file || typeof file !== "string") {
      return res.status(400).json({
        success: false,
        error: "Missing or invalid file parameter",
      })
    }

    // Security: prevent directory traversal
    if (file.includes("..")) {
      return res.status(403).json({
        success: false,
        error: "Invalid path",
      })
    }

    // Construct full path
    const chunkFilePath = path.resolve(
      __dirname,
      "../../..",
      "data/chunks",
      file
    )

    console.log("[CHUNKING-API] Loading chunks from:", chunkFilePath)

    if (!chunkFilePath.includes("data/chunks")) {
      return res.status(403).json({
        success: false,
        error: "Access denied",
      })
    }

    if (!fs.existsSync(chunkFilePath)) {
      return res.status(404).json({
        success: false,
        error: "Chunk file not found",
      })
    }

    const chunks = await chunkingService.loadChunks(chunkFilePath)

    console.log(
      "[CHUNKING-API] Loaded",
      chunks.length,
      "chunks from",
      path.basename(chunkFilePath)
    )

    res.json({
      success: true,
      count: chunks.length,
      chunks,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[CHUNKING-API] Error loading chunks:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

/**
 * GET /api/chunking/list - List available chunk files
 */
router.get("/list", (req: Request, res: Response) => {
  try {
    const chunksDir = path.resolve(__dirname, "../../..", "data/chunks")

    if (!fs.existsSync(chunksDir)) {
      return res.json({
        success: true,
        files: [],
      })
    }

    const files = fs
      .readdirSync(chunksDir)
      .filter((f) => f.endsWith("_chunks.jsonl"))
      .map((filename) => {
        const filePath = path.join(chunksDir, filename)
        const stat = fs.statSync(filePath)

        return {
          name: filename,
          size: `${(stat.size / 1024).toFixed(2)} KB`,
          created: stat.mtime.toISOString(),
        }
      })
      .sort((a, b) => new Date(b.created).getTime() - new Date(a.created).getTime())

    console.log("[CHUNKING-API] Found", files.length, "chunk files")

    res.json({
      success: true,
      count: files.length,
      files,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[CHUNKING-API] Error listing chunk files:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

/**
 * GET /api/chunking/stats - Get statistics for a chunk file
 * Query: { file: string }
 */
router.get("/stats", async (req: Request, res: Response) => {
  try {
    const { file } = req.query

    if (!file || typeof file !== "string") {
      return res.status(400).json({
        success: false,
        error: "Missing or invalid file parameter",
      })
    }

    // Security: prevent directory traversal
    if (file.includes("..")) {
      return res.status(403).json({
        success: false,
        error: "Invalid path",
      })
    }

    const chunkFilePath = path.resolve(
      __dirname,
      "../../..",
      "data/chunks",
      file
    )

    if (!chunkFilePath.includes("data/chunks") || !fs.existsSync(chunkFilePath)) {
      return res.status(403).json({
        success: false,
        error: "Access denied or file not found",
      })
    }

    const chunks = await chunkingService.loadChunks(chunkFilePath)

    // Calculate statistics
    const stats = {
      totalChunks: chunks.length,
      totalTokens: 0,
      avgTokens: 0,
      maxTokens: 0,
      minTokens: Infinity,
      typeDistribution: {} as Record<string, number>,
      pageRange: { min: Infinity, max: 0 },
    }

    for (const chunk of chunks) {
      stats.totalTokens += chunk.token_count
      stats.maxTokens = Math.max(stats.maxTokens, chunk.token_count)
      stats.minTokens = Math.min(stats.minTokens, chunk.token_count)

      stats.typeDistribution[chunk.type] =
        (stats.typeDistribution[chunk.type] || 0) + 1

      stats.pageRange.min = Math.min(stats.pageRange.min, chunk.page_start)
      stats.pageRange.max = Math.max(stats.pageRange.max, chunk.page_end)
    }

    stats.avgTokens = Math.round(stats.totalTokens / chunks.length)
    stats.minTokens = stats.minTokens === Infinity ? 0 : stats.minTokens

    console.log("[CHUNKING-API] Stats for", file, ":", stats)

    res.json({
      success: true,
      file,
      stats,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[CHUNKING-API] Error calculating stats:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

export default router
