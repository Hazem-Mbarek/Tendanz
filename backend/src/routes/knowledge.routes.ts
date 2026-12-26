import express, { Router, Request, Response } from "express"
import * as fs from "fs"
import * as path from "path"
import sqlite3 from "sqlite3"
import multer from "multer"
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
 * Track extraction progress for each file
 * Maps fileId -> { step, progress, status, message }
 */
const extractionProgress = new Map<string, {
  fileId: string
  fileName: string
  status: 'pending' | 'validating' | 'extracting' | 'classifying' | 'structuring' | 'tables' | 'complete' | 'failed'
  currentStep: string
  progress: number // 0-100
  message: string
  startTime: number
  updateTime: number
  error?: string
}>()

// Configure multer for file uploads
const upload = multer({
  storage: multer.diskStorage({
    destination: (req: any, file: any, cb: any) => {
      const uploadDir = path.resolve(__dirname, "../../..", "data/knowledge/files")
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
    const filesDir = path.resolve(__dirname, "../../..", "data/knowledge/files")
    
    if (!fs.existsSync(filesDir)) {
      return res.json({
        success: true,
        files: [],
      })
    }

    const files = fs.readdirSync(filesDir)
    const fileList = files.map((filename) => {
      const filePath = path.join(filesDir, filename)
      const stat = fs.statSync(filePath)
      
      return {
        id: filename,
        name: filename,  // Use filename as-is (no timestamp prefix anymore)
        size: `${(stat.size / 1024 / 1024).toFixed(2)} MB`,
        lastUpdated: new Date(stat.mtime).toLocaleString(),
        type: "document",
      }
    })

    console.log("[KNOWLEDGE] Loaded", fileList.length, "files from knowledge base")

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
    console.log("[KNOWLEDGE] Getting extraction progress for:", fileId)
    
    const progress = extractionProgress.get(fileId)
    
    if (progress) {
      // Return in-memory progress if available
      return res.json({
        success: true,
        status: progress.status,
        progress: progress.progress,
        currentStep: progress.currentStep,
        message: progress.message,
        error: progress.error,
      })
    }
    
    // Check if extraction output exists for this file
    const extractionOutputDir = path.resolve(__dirname, "../../..", "backend/pdf_extraction_output")
    
    if (fs.existsSync(extractionOutputDir)) {
      const extractionFiles = fs.readdirSync(extractionOutputDir)
      
      // Look for a recent extraction file (created in the last 5 minutes)
      const fiveMinutesAgo = Date.now() - (5 * 60 * 1000)
      
      for (const file of extractionFiles.sort().reverse()) {
        if (!file.endsWith('.json')) continue
        
        const filePath = path.join(extractionOutputDir, file)
        try {
          const stat = fs.statSync(filePath)
          
          // Check if file was created recently
          if (stat.mtime.getTime() > fiveMinutesAgo) {
            const extractionData = JSON.parse(fs.readFileSync(filePath, 'utf-8'))
            
            if (extractionData.status === 'success') {
              console.log("[KNOWLEDGE] Found completed extraction for:", file)
              return res.json({
                success: true,
                status: 'complete',
                progress: 100,
                currentStep: 'Complete',
                message: 'Extraction complete',
              })
            }
          }
        } catch (e) {
          // Skip invalid files
          continue
        }
      }
    }
    
    // No extraction found in memory or on disk - still pending/not started
    res.json({
      success: true,
      status: 'pending',
      progress: 5,
      currentStep: 'Validating PDF',
      message: 'Extraction not yet started',
    })
  } catch (error) {
    const errorMessage = error instanceof Error ? error.message : String(error)
    console.error("[KNOWLEDGE] Error getting extraction progress:", errorMessage)
    
    // Don't return 500 - return a valid response so fetch doesn't fail
    res.json({
      success: true,
      status: 'pending',
      progress: 5,
      currentStep: 'Error checking status',
      message: `Error: ${errorMessage}`,
    })
  }
})

// DELETE /api/knowledge/files/:id - Delete a file
router.delete("/files/:id", async (req: Request, res: Response) => {
  try {
    const fileId = req.params.id
    const filePath = path.resolve(__dirname, "../../..", "data/knowledge/files", fileId)
    
    // Security: prevent directory traversal
    if (!filePath.includes("data/knowledge/files")) {
      return res.status(403).json({
        success: false,
        error: "Access denied",
      })
    }

    if (!fs.existsSync(filePath)) {
      return res.status(404).json({
        success: false,
        error: "File not found",
      })
    }

    fs.unlinkSync(filePath)
    console.log("[KNOWLEDGE] File deleted:", fileId)

    res.json({
      success: true,
      message: "File deleted successfully",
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
 * Trigger PDF extraction and chunking asynchronously
 */
function triggerPDFExtractionWithChunking(filePath: string, productType: string = "auto"): Promise<void> {
  return new Promise((resolve, reject) => {
    const fileName = path.basename(filePath)
    console.log("[KNOWLEDGE] Starting PDF extraction with chunking for:", filePath)

    // Initialize progress tracking
    extractionProgress.set(fileName, {
      fileId: fileName,
      fileName: fileName,
      status: 'validating',
      currentStep: 'Validating PDF',
      progress: 5,
      message: 'Checking file validity',
      startTime: Date.now(),
      updateTime: Date.now(),
    })

    // Build path to Python script
    const backendDir = path.resolve(__dirname, "../..")
    const extractionScript = path.join(backendDir, "src/pdf_ingestion/pipeline.py")
    
    // Run Python extraction script
    // Timeout: 10 minutes (600s) for large PDFs (79+ pages) with Docling neural extraction
    const pythonProcess = spawn("python", [extractionScript, filePath], {
      cwd: backendDir,
      timeout: 600000, // 10 minute timeout
    })

    let stderr = ""
    let stdout = ""

    pythonProcess.stdout?.on("data", (data) => {
      stdout += data.toString()
      const output = data.toString()
      console.log("[EXTRACTION-STDOUT]", output)
      
      // Parse progress from Python output
      if (output.includes("VALIDATION")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'validating',
          currentStep: 'Validating PDF',
          progress: 10,
          message: 'Validating PDF file',
          updateTime: Date.now(),
        })
      } else if (output.includes("TEXT EXTRACTION")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'extracting',
          currentStep: 'Extracting text',
          progress: 30,
          message: 'Extracting text from PDF',
          updateTime: Date.now(),
        })
      } else if (output.includes("CLASSIFICATION")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'classifying',
          currentStep: 'Classifying document',
          progress: 50,
          message: 'Analyzing document type and category',
          updateTime: Date.now(),
        })
      } else if (output.includes("STRUCTURE DETECTION")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'structuring',
          currentStep: 'Detecting structure',
          progress: 65,
          message: 'Finding headings and sections',
          updateTime: Date.now(),
        })
      } else if (output.includes("TABLE EXTRACTION")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'tables',
          currentStep: 'Extracting tables',
          progress: 80,
          message: 'Processing tables',
          updateTime: Date.now(),
        })
      } else if (output.includes("EXTRACTION COMPLETE")) {
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'complete',
          currentStep: 'Complete',
          progress: 100,
          message: 'Extraction finished successfully',
          updateTime: Date.now(),
        })
      }
    })

    pythonProcess.stderr?.on("data", (data) => {
      stderr += data.toString()
      console.log("[EXTRACTION-STDERR]", data.toString())
    })

    pythonProcess.on("close", (code) => {
      if (code === 0) {
        console.log("[KNOWLEDGE] PDF extraction completed successfully")
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'complete',
          progress: 100,
          updateTime: Date.now(),
        })

        // Trigger chunking after extraction completes
        console.log("[KNOWLEDGE] Triggering chunking after extraction...")
        chunkingService.startChunking(filePath, productType).catch((error) => {
          console.error("[KNOWLEDGE] Error during chunking:", error)
        })

        resolve()
      } else {
        const errorMsg = `Extraction process exited with code ${code}: ${stderr}`
        console.error("[KNOWLEDGE] PDF extraction failed:", errorMsg)
        extractionProgress.set(fileName, {
          ...extractionProgress.get(fileName)!,
          status: 'failed',
          progress: 0,
          error: errorMsg,
          updateTime: Date.now(),
        })
        reject(new Error(errorMsg))
      }
    })

    pythonProcess.on("error", (error) => {
      console.error("[KNOWLEDGE] Failed to start extraction process:", error)
      extractionProgress.set(fileName, {
        ...extractionProgress.get(fileName)!,
        status: 'failed',
        progress: 0,
        error: error.message,
        updateTime: Date.now(),
      })
      reject(error)
    })
  })
}

export default router
