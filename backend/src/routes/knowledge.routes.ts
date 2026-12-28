import express, { Router, Request, Response } from "express"
import * as fs from "fs"
import * as path from "path"
import sqlite3 from "sqlite3"
import multer from "multer"
import { spawn } from "child_process"
import type { Express } from "express"
import { chunkingService } from "../services/chunking.service"

const router = Router()

// Extend Express Request to include file property
declare global {
  namespace Express {
    interface Request {
      file?: Express.Multer.File
    }
  }
}

/**
 * Track extraction + chunking progress for each file
 * Maps fileId -> { step, progress, status, message }
 * Progress: 0-50 = extraction, 50-100 = chunking
 */
const extractionProgress = new Map<string, {
  fileId: string
  fileName: string
  status: 'pending' | 'validating' | 'extracting' | 'classifying' | 'structuring' | 'tables' | 'chunking' | 'complete' | 'failed'
  currentStep: string
  progress: number // 0-100 (0-50 extraction, 50-100 chunking)
  message: string
  startTime: number
  updateTime: number
  error?: string
  phase?: 'extraction' | 'chunking' // which phase we're in
}>()

// Configure multer for file uploads
const upload = multer({
  storage: multer.diskStorage({
    destination: (req: any, file: any, cb: any) => {
      // Save uploads to data/knowledge/ where other PDFs are stored
      const uploadDir = path.resolve(__dirname, "../../..", "data/knowledge")
      if (!fs.existsSync(uploadDir)) {
        fs.mkdirSync(uploadDir, { recursive: true })
      }
      cb(null, uploadDir)
    },
    filename: (req: any, file: any, cb: any) => {
      // Keep original filename without timestamp
      cb(null, file.originalname)
    }
  }),
  fileFilter: (req: any, file: any, cb: any) => {
    // Allow PDF files only
    if (file.mimetype === "application/pdf") {
      cb(null, true)
    } else {
      cb(new Error("Only PDF files are allowed"))
    }
  }
})

// POST /api/knowledge/upload - Upload a file
router.post("/upload", upload.single("file"), async (req: Request, res: Response) => {
  try {
    if (!req.file) {
      return res.status(400).json({
        success: false,
        error: "No file uploaded",
      })
    }

    console.log("[KNOWLEDGE] File uploaded successfully:", (req.file as any).filename)

    const uploadedFile = {
      id: (req.file as any).filename,
      name: (req.file as any).originalname,
      size: `${((req.file as any).size / 1024 / 1024).toFixed(2)} MB`,
      lastUpdated: "just now",
      type: "document",
    }

    // Trigger PDF extraction and chunking asynchronously (don't wait for completion)
    const filePath = (req.file as any).path
    triggerPDFExtractionWithChunking(filePath).catch((error) => {
      console.error("[KNOWLEDGE] Error triggering PDF extraction with chunking:", error)
    })

    res.json({
      success: true,
      message: "File uploaded successfully. Extraction started.",
      file: uploadedFile,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error uploading file:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/files - List all uploaded files
router.get("/files", async (req: Request, res: Response) => {
  try {
    // Disable caching for file list (always fresh from disk)
    res.set('Cache-Control', 'no-store, no-cache, must-revalidate, proxy-revalidate');
    res.set('Pragma', 'no-cache');
    res.set('Expires', '0');
    
    // PDFs are stored in data/knowledge/ directory
    const filesDir = path.resolve(__dirname, "../../..", "data/knowledge")
    
    console.log("[KNOWLEDGE-FILES] Reading from:", filesDir)
    
    if (!fs.existsSync(filesDir)) {
      console.log("[KNOWLEDGE-FILES] Directory does not exist!")
      return res.json({
        success: true,
        files: [],
      })
    }

    const files = fs.readdirSync(filesDir)
    console.log("[KNOWLEDGE-FILES] Found entries:", files)
    
    const fileMap = new Map<string, any>() // Deduplicate by filename
    
    files.forEach((filename) => {
      // Only include PDF files
      if (!filename.toLowerCase().endsWith('.pdf')) {
        return
      }
      
      const filePath = path.join(filesDir, filename)
      
      // Skip if it's a directory
      const stat = fs.statSync(filePath)
      if (stat.isDirectory()) {
        return
      }
      
      fileMap.set(filename, {
        id: filename,
        name: filename,
        size: `${(stat.size / 1024 / 1024).toFixed(2)} MB`,
        lastUpdated: new Date(stat.mtime).toLocaleString(),
        type: "document",
      })
    })

    const fileList = Array.from(fileMap.values())
      .sort((a, b) => {
        // Sort by lastUpdated in descending order (newest first)
        const dateA = new Date(a.lastUpdated).getTime()
        const dateB = new Date(b.lastUpdated).getTime()
        return dateB - dateA
      })

    console.log("[KNOWLEDGE-FILES] Returning", fileList.length, "PDF files")
    console.log("[KNOWLEDGE-FILES] File IDs:", fileList.map(f => f.id))

    res.json({
      success: true,
      files: fileList,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error listing files:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/extraction-progress/:fileId - Get extraction progress
router.get("/extraction-progress/:fileId", (req: Request, res: Response) => {
  try {
    const { fileId } = req.params
    
    const progress = extractionProgress.get(fileId)
    
    if (progress) {
      // Return in-memory progress
      const response = {
        success: true,
        status: progress.status,
        progress: progress.progress,
        currentStep: progress.currentStep,
        message: progress.message,
        error: progress.error,
        isComplete: progress.status === 'complete' || progress.status === 'failed', // Signal to stop polling
      }
      
      // Log only on status changes (not every poll)
      if (progress.status === 'complete' || progress.status === 'failed') {
        console.log(`[KNOWLEDGE] Extraction ${progress.status} for: ${fileId}`)
      }
      
      // Auto-cleanup completed/failed entries after 1 minute
      if (progress.status === 'complete' || progress.status === 'failed') {
        setTimeout(() => {
          extractionProgress.delete(fileId)
          console.log(`[KNOWLEDGE] Cleaned up progress record for: ${fileId}`)
        }, 60000) // 1 minute
      }
      
      return res.json(response)
    }
    
    // Check if chunking output exists for this file
    const chunksDir = path.resolve(__dirname, "../../..", "data/chunks")
    
    if (fs.existsSync(chunksDir)) {
      const chunkFiles = fs.readdirSync(chunksDir)
      const fileNameWithoutExt = path.basename(fileId, ".pdf")
      
      // Look for chunks file matching this PDF
      for (const file of chunkFiles) {
        if (file.includes(fileNameWithoutExt) && file.endsWith("_chunks.jsonl")) {
          console.log(`[KNOWLEDGE] Found chunks for: ${fileId}`)
          return res.json({
            success: true,
            status: 'complete',
            progress: 100,
            currentStep: 'Complete',
            message: 'Extraction and chunking complete',
            isComplete: true, // Signal to stop polling
          })
        }
      }
    }
    
    // No progress record or output found - not started yet
    res.json({
      success: true,
      status: 'pending',
      progress: 5,
      currentStep: 'Waiting to start',
      message: 'Extraction not yet started',
      isComplete: false,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error getting extraction progress:", errorMessage)
    
    res.json({
      success: true,
      status: 'pending',
      progress: 5,
      currentStep: 'Error checking status',
      message: `Error: ${errorMessage}`,
      isComplete: false,
    })
  }
})

// DELETE /api/knowledge/files/:id - Delete a file
router.delete("/files/:id", async (req: Request, res: Response) => {
  try {
    const fileId = req.params.id
    // PDFs are stored in data/knowledge/ directory
    const filePath = path.resolve(__dirname, "../../..", "data/knowledge", fileId)
    const baseDir = path.resolve(__dirname, "../../..", "data/knowledge")
    
    // Security: prevent directory traversal
    if (!filePath.startsWith(baseDir)){
      return res.status(403).json({
        success: false,
        error: "Access denied",
      })
    }

    // Get the base filename without extension
    const fileNameWithoutExt = path.basename(fileId, path.extname(fileId))
    const pipelineRoot = path.resolve(__dirname, "../../..", "pipeline")
    
    // Delete the PDF file
    if (fs.existsSync(filePath)) {
      fs.unlinkSync(filePath)
      console.log("[KNOWLEDGE] File deleted:", fileId)
    }
    
    // Delete all pipeline output files for this document
    const outputDirs = [
      path.join(pipelineRoot, "2_extraction", "outputs"),
      path.join(pipelineRoot, "3_hierarchy", "outputs"),
      path.join(pipelineRoot, "6_chunks", "outputs"),
      path.join(pipelineRoot, "7_embeddings", "outputs"),
    ]
    
    for (const dir of outputDirs) {
      if (fs.existsSync(dir)) {
        const files = fs.readdirSync(dir)
        for (const file of files) {
          // Match files that start with the document name
          if (file.startsWith(fileNameWithoutExt)) {
            const filePath = path.join(dir, file)
            fs.unlinkSync(filePath)
            console.log("[KNOWLEDGE] Deleted pipeline output:", filePath)
          }
        }
      }
    }
    
    // Delete data/chunks cache for this file
    const chunksDir = path.resolve(__dirname, "../../..", "data", "chunks")
    if (fs.existsSync(chunksDir)) {
      const chunkFile = path.join(chunksDir, `${fileNameWithoutExt}.jsonl`)
      if (fs.existsSync(chunkFile)) {
        fs.unlinkSync(chunkFile)
        console.log("[KNOWLEDGE] Deleted chunks cache:", chunkFile)
      }
    }

    // Delete from Qdrant vector database
    try {
      const { spawn } = require('child_process')
      const script = path.join(__dirname, "../../..", "ingest", "delete_from_qdrant.py")
      
      await new Promise<void>((resolve, reject) => {
        const proc = spawn("python", [script, fileNameWithoutExt], {
          cwd: path.resolve(__dirname, "../../.."),
        })
        
        proc.on("close", (code: number) => {
          if (code === 0) {
            console.log("[KNOWLEDGE] Deleted from Qdrant:", fileNameWithoutExt)
            resolve()
          } else {
            console.warn("[KNOWLEDGE] Warning: Failed to delete from Qdrant (code:", code, ")")
            resolve() // Don't fail if Qdrant delete fails
          }
        })
        
        proc.on("error", (err: any) => {
          console.warn("[KNOWLEDGE] Warning: Could not call Qdrant delete:", err.message)
          resolve() // Don't fail if script doesn't exist
        })
      })
    } catch (err) {
      console.warn("[KNOWLEDGE] Warning: Qdrant deletion failed:", err)
      // Don't fail the whole operation if Qdrant delete fails
    }

    res.json({
      success: true,
      message: "File and all associated outputs deleted successfully",
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error deleting file:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/extraction-status/:fileId - Check if extraction is complete
router.get("/extraction-status/:fileId", async (req: Request, res: Response) => {
  try {
    const fileId = req.params.fileId
    console.log("[KNOWLEDGE] Checking extraction status for file:", fileId)
    
    // Look for corresponding extraction JSON output
    // The extraction creates FILE_*.json in backend/pdf_extraction_output/
    // We need to map the uploaded filename to the extraction output
    
    // For now, check if extraction JSON exists by scanning the extraction output directory
    const extractionOutputDir = path.resolve(__dirname, "../../pdf_extraction_output")
    
    if (!fs.existsSync(extractionOutputDir)) {
      return res.json({
        success: true,
        extracted: false,
        reason: "No extraction output directory",
      })
    }
    
    const extractionFiles = fs.readdirSync(extractionOutputDir)
    const latestExtraction = extractionFiles
      .filter(f => f.endsWith('.json'))
      .sort()
      .reverse()[0]
    
    if (!latestExtraction) {
      return res.json({
        success: true,
        extracted: false,
        reason: "No extraction files found",
      })
    }
    
    // Read the latest extraction to verify it's complete
    const extractionPath = path.join(extractionOutputDir, latestExtraction)
    const extractionData = JSON.parse(fs.readFileSync(extractionPath, 'utf-8'))
    
    const isComplete = extractionData.status === 'success' && extractionData.documents?.length > 0
    
    console.log("[KNOWLEDGE] Extraction status:", isComplete ? "COMPLETE" : "PENDING")
    
    res.json({
      success: true,
      extracted: isComplete,
      extractionFile: latestExtraction,
      status: extractionData.status,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error checking extraction status:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/file?path=...
router.get("/file", async (req: Request, res: Response) => {
  try {
    let filePath = req.query.path as string
    
    console.log("[KNOWLEDGE] File request received")
    console.log("[KNOWLEDGE] Raw path param:", filePath)
    console.log("[KNOWLEDGE] Current working directory:", process.cwd())

    if (!filePath) {
      console.warn("[KNOWLEDGE] Missing path parameter")
      return res.status(400).json({
        success: false,
        error: "Missing path parameter",
      })
    }

    // Normalize the path first
    let normalizedPath = path.normalize(filePath)
    console.log("[KNOWLEDGE] After normalize:", normalizedPath)
    
    // Convert backslashes to forward slashes for consistent comparison (Windows compatibility)
    normalizedPath = normalizedPath.replace(/\\/g, '/')
    console.log("[KNOWLEDGE] After slash normalization:", normalizedPath)
    
    // Security: prevent directory traversal
    if (normalizedPath.includes("..")) {
      console.warn("[KNOWLEDGE] Directory traversal attempt blocked:", normalizedPath)
      return res.status(403).json({
        success: false,
        error: "Invalid path",
      })
    }

    // Only allow files from data directory (NOW checking after slash conversion)
    if (!normalizedPath.startsWith("data/knowledge")) {
      console.warn("[KNOWLEDGE] Access denied - path not in data/knowledge:", normalizedPath)
      return res.status(403).json({
        success: false,
        error: "Access denied",
      })
    }

    // Convert back to OS-specific path for file system operations
    // Go up one level from backend directory to reach project root
    const osPath = path.join(...normalizedPath.split('/'))
    const fullPath = path.join(process.cwd(), "..", osPath)
    console.log("[KNOWLEDGE] Full path for file system:", fullPath)

    // Check if file exists
    if (!fs.existsSync(fullPath)) {
      console.warn("[KNOWLEDGE] File not found:", fullPath)
      return res.status(404).json({
        success: false,
        error: "File not found",
      })
    }

    // Check if it's a directory
    const stat = fs.statSync(fullPath)
    if (stat.isDirectory()) {
      console.warn("[KNOWLEDGE] Path is a directory:", fullPath)
      return res.status(400).json({
        success: false,
        error: "Path is a directory",
      })
    }

    console.log("[KNOWLEDGE] Serving file:", normalizedPath, "Size:", stat.size, "bytes")

    // Read and send file
    const content = fs.readFileSync(fullPath, "utf-8")
    console.log("[KNOWLEDGE] File read successfully, content length:", content.length)
    
    res.json({
      success: true,
      content,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error serving file:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/database/tables - List all database tables with their contents
router.get("/database/tables", async (req: Request, res: Response) => {
  try {
    console.log("[KNOWLEDGE] Database tables list requested")
    
    // Use same path resolution as file serving - go up one level from backend to root
    const dbPath = path.resolve(__dirname, "../../..", "data/knowledge/company/database/loghub.db")
    console.log("[KNOWLEDGE] Opening database at:", dbPath)
    
    const db = new sqlite3.Database(dbPath, (err) => {
      if (err) {
        console.error("[KNOWLEDGE] Database open error:", err)
        return res.status(500).json({
          success: false,
          error: "Failed to open database",
        })
      }

      // Get list of all tables
      db.all(
        "SELECT name FROM sqlite_master WHERE type='table' AND name NOT LIKE 'sqlite_%' ORDER BY name",
        async (err, tables: any[]) => {
          if (err) {
            console.error("[KNOWLEDGE] Error listing tables:", err)
            db.close()
            return res.status(500).json({
              success: false,
              error: "Failed to list tables",
            })
          }

          try {
            const tablesData: any[] = []

            for (const table of tables) {
              const tableName = table.name
              console.log(`[KNOWLEDGE] Processing table: ${tableName}`)

              // Get row count
              const countResult: any = await new Promise((resolve) => {
                db.get(`SELECT COUNT(*) as count FROM ${tableName}`, (err, row) => {
                  resolve(row || { count: 0 })
                })
              })

              // Get first 5 rows
              const rows: any = await new Promise((resolve) => {
                db.all(`SELECT * FROM ${tableName} LIMIT 100`, (err, rows) => {
                  resolve(rows || [])
                })
              })

              // Get column info
              const columns: any = await new Promise((resolve) => {
                db.all(`PRAGMA table_info(${tableName})`, (err, cols) => {
                  resolve(cols || [])
                })
              })

              tablesData.push({
                name: tableName,
                rowCount: countResult.count,
                columns: columns.map((c: any) => ({ name: c.name, type: c.type })),
                sampleRows: rows,
              })
            }

            console.log(`[KNOWLEDGE] Database read complete: ${tablesData.length} tables`)
            db.close()

            res.json({
              success: true,
              tables: tablesData,
            })
          } catch (error) {
            const errorMessage = error instanceof Error ? error.message : String(error)
            console.error("[KNOWLEDGE] Error processing tables:", errorMessage)
            db.close()
            res.status(500).json({
              success: false,
              error: errorMessage,
            })
          }
        }
      )
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error in database tables endpoint:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

// GET /api/knowledge/jsonl-records?source=faq|cmr - List records from JSONL files
router.get("/jsonl-records", async (req: Request, res: Response) => {
  try {
    const source = req.query.source as string
    
    if (!source || !["faq", "cmr"].includes(source)) {
      return res.status(400).json({
        success: false,
        error: "Invalid or missing source parameter. Must be 'faq' or 'cmr'",
      })
    }

    console.log("[KNOWLEDGE] JSONL records requested for source:", source)
    
    const filePath = source === "faq" 
      ? path.resolve(__dirname, "../../..", "data/knowledge/faq/faq.jsonl")
      : path.resolve(__dirname, "../../..", "data/knowledge/cmr/cmr.jsonl")
    
    console.log("[KNOWLEDGE] Reading JSONL file:", filePath)

    if (!fs.existsSync(filePath)) {
      return res.status(404).json({
        success: false,
        error: "JSONL file not found",
      })
    }

    const content = fs.readFileSync(filePath, "utf-8")
    const lines = content.trim().split("\n")
    const records: any[] = []

    for (const line of lines) {
      if (line.trim()) {
        try {
          records.push(JSON.parse(line))
        } catch (e) {
          console.warn("[KNOWLEDGE] Failed to parse JSONL line")
        }
      }
    }

    console.log("[KNOWLEDGE] Loaded", records.length, "records from", source)

    res.json({
      success: true,
      source,
      count: records.length,
      records,
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error reading JSONL records:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

/**
 * Determine product type from PDF filename
 */
function getProductTypeFromFilename(filename: string): string {
  const lowerName = filename.toLowerCase()
  
  if (lowerName.includes("cg1") || lowerName.includes("snr")) {
    return "santé SNR"
  } else if (lowerName.includes("cg2") || lowerName.includes("sr")) {
    return "santé SR"
  } else if (lowerName.includes("cg3") || lowerName.includes("auto")) {
    return "auto"
  } else if (lowerName.includes("cg4") || lowerName.includes("mrh")) {
    return "MRH"
  }
  
  return "auto" // default
}

/**
 * Trigger PDF extraction and chunking asynchronously
 */
function triggerPDFExtractionWithChunking(filePath: string, productType?: string): Promise<void> {
  return new Promise((resolve, reject) => {
    const fileName = path.basename(filePath)
    const fileNameWithoutExt = path.basename(filePath, ".pdf")
    
    // Auto-detect product type from filename if not provided
    const detectedProductType = productType || getProductTypeFromFilename(fileName)
    
    console.log("[KNOWLEDGE] Starting PDF extraction with chunking for:", filePath)
    console.log("[KNOWLEDGE] Product type:", detectedProductType)

    // Initialize progress tracking
    extractionProgress.set(fileName, {
      fileId: fileName,
      fileName: fileName,
      status: 'validating',
      currentStep: 'Starting pipeline...',
      progress: 2,
      message: 'Initializing extraction and chunking',
      startTime: Date.now(),
      updateTime: Date.now(),
      phase: 'extraction',
    })

    // Build path to new pipeline integration script
    const backendDir = path.resolve(__dirname, "../..")
    const pipelineScript = path.join(backendDir, "../ingest/pipeline_integration.py")
    
    console.log(`[KNOWLEDGE] Running: python ${pipelineScript} ${filePath} ${detectedProductType}`)
    
    // Run the new pipeline integration directly
    const pythonProcess = spawn("python", [pipelineScript, filePath, detectedProductType], {
      cwd: backendDir,
      timeout: 2400000, // 40 minute timeout for large PDFs with embedding
    })

    let stderr = ""
    let stdout = ""
    let lastProgress = 0

    pythonProcess.stdout?.on("data", (data: Buffer) => {
      stdout += data.toString()
      const output = data.toString()
      console.log("[PIPELINE]", output)
      
      // Parse JSON status messages from pipeline_integration.py
      try {
        const lines = output.split('\n')
        for (const line of lines) {
          if (line.trim().startsWith('{')) {
            const status = JSON.parse(line)
            
            if (status.status && status.progress !== undefined) {
              lastProgress = status.progress
              
              // Map extraction (0-50) and chunking (50-100) phases
              let mappedStatus = status.status
              if (status.phase === 'extraction') {
                // Keep extraction phase as-is
                mappedStatus = 'extracting'
              } else if (status.phase === 'chunking') {
                mappedStatus = 'chunking'
              }
              
              extractionProgress.set(fileName, {
                ...extractionProgress.get(fileName)!,
                status: mappedStatus,
                currentStep: status.message,
                progress: status.progress,
                message: status.message,
                phase: status.phase,
                updateTime: Date.now(),
              })
              
              console.log(`[KNOWLEDGE-PROGRESS] ${fileName}: ${status.progress}% - ${status.message}`)
            }
          }
        }
      } catch (e) {
        // Not JSON, skip
      }
    })

    pythonProcess.stderr?.on("data", (data: Buffer) => {
      stderr += data.toString()
      console.log("[PIPELINE-STDERR]", data.toString())
    })

    pythonProcess.on("close", (code: number) => {
      if (code === 0) {
        console.log("[KNOWLEDGE] Pipeline completed successfully")
        
        // Extract stats from last status message
        let stats = {
          chunk_count: 0,
          median_tokens: 0,
          avg_tokens: 0
        }
        
        try {
          const lines = stdout.split('\n')
          for (let i = lines.length - 1; i >= 0; i--) {
            if (lines[i].trim().startsWith('{')) {
              const status = JSON.parse(lines[i])
              if (status.stats) {
                stats = status.stats
                break
              }
            }
          }
        } catch (e) {
          // Couldn't parse stats
        }
        
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'complete',
          currentStep: 'Complete',
          progress: 100,
          message: `Successfully extracted and chunked ${stats.chunk_count} chunks`,
          phase: 'chunking',
          updateTime: Date.now(),
        })
        
        resolve()
      } else {
        console.error("[KNOWLEDGE] Pipeline failed with code:", code)
        const errorMsg = `Pipeline process exited with code ${code}`
        
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'failed',
          currentStep: 'Failed',
          progress: lastProgress,
          message: errorMsg,
          error: stderr || errorMsg,
          updateTime: Date.now(),
        })
        
        reject(new Error(errorMsg))
      }
    })

    pythonProcess.on("error", (error) => {
      console.error("[KNOWLEDGE] Failed to start pipeline process:", error)
      
      extractionProgress.set(fileName, {
        ...extractionProgress.get(fileName)!,
        status: 'failed',
        currentStep: 'Error',
        progress: 0,
        message: error.message,
        error: error.message,
        updateTime: Date.now(),
      })
      
      reject(error)
    })
  })
}

// POST /api/knowledge/search - Search embeddings in Qdrant
router.post("/search", async (req: Request, res: Response) => {
  try {
    const { query_text, file_id, limit } = req.body
    
    if (!query_text) {
      return res.status(400).json({
        success: false,
        error: "query_text is required"
      })
    }
    
    const backendDir = path.resolve(__dirname, "../..")
    const searchScript = path.join(backendDir, "../ingest/search_embeddings.py")
    
    // Call Python script to search
    const { spawn } = require('child_process')
    
    const proc = spawn("python", [
      searchScript,
      query_text,
      file_id || "all",
      String(limit || 5)
    ], {
      cwd: backendDir,
    })
    
    let stdout = ""
    let stderr = ""
    
    proc.stdout?.on("data", (data: Buffer) => {
      stdout += data.toString()
    })
    
    proc.stderr?.on("data", (data: Buffer) => {
      stderr += data.toString()
    })
    
    proc.on("close", (code: number) => {
      if (code === 0) {
        try {
          const results = JSON.parse(stdout)
          res.json({
            success: true,
            results: results
          })
        } catch (e) {
          res.status(500).json({
            success: false,
            error: "Failed to parse search results"
          })
        }
      } else {
        console.error("[KNOWLEDGE] Search error:", stderr)
        res.status(500).json({
          success: false,
          error: "Search failed: " + stderr
        })
      }
    })
    
    proc.on("error", (err: any) => {
      res.status(500).json({
        success: false,
        error: "Search error: " + err.message
      })
    })
    
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error searching:", errorMessage)
    res.status(500).json({
      success: false,
      error: errorMessage,
    })
  }
})

export default router
