"use client"

import { useState, useEffect, useRef } from "react"
import { motion } from "framer-motion"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Button } from "@/components/ui/button"
import { FileText, Database, Users, Settings, Plus, Loader2, Trash2 } from "lucide-react"
import { cn } from "@/lib/utils"

export interface RAGFile {
  id: string
  name: string
  type: "document" | "data" | "contacts" | "config"
  size: string
  lastUpdated: string
  extractionStatus?: "pending" | "validating" | "extracting" | "classifying" | "structuring" | "tables" | "complete" | "failed"
  extractionProgress?: number
  extractionCurrentStep?: string
  extractionMessage?: string
}

export interface RAGFilesProps {
  onFileSelect?: (file: RAGFile) => void
  selectedFileId?: string | null
}

const fileTypeIcons = {
  document: FileText,
  data: Database,
  contacts: Users,
  config: Settings,
}

const fileTypeColors = {
  document: "text-blue-600 bg-blue-500/10 border-blue-500/30",
  data: "text-purple-600 bg-purple-500/10 border-purple-500/30",
  contacts: "text-amber-600 bg-amber-500/10 border-amber-500/30",
  config: "text-emerald-600 bg-emerald-500/10 border-emerald-500/30",
}

export function RAGFiles({ onFileSelect, selectedFileId }: RAGFilesProps) {
  const [files, setFiles] = useState<RAGFile[]>([])
  const [isLoading, setIsLoading] = useState(true)
  const [isUploading, setIsUploading] = useState(false)
  const [deletingId, setDeletingId] = useState<string | null>(null)
  const [extractingIds, setExtractingIds] = useState<Set<string>>(new Set())
  const lastFetchRef = useRef<number>(0)

  // Fetch files on mount
  useEffect(() => {
    fetchFiles()
  }, [])

  // Poll for extraction status
  useEffect(() => {
    if (extractingIds.size === 0) return

    const interval = setInterval(async () => {
      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:5000"
      
      // Update progress for each extracting file
      const updatedFiles = [...files]
      let stillExtracting = new Set<string>()
      
      for (const fileId of extractingIds) {
        try {
          const response = await fetch(`${backendUrl}/api/knowledge/extraction-progress/${fileId}`)
          const data = await response.json()
          
          if (data.success) {
            const fileIndex = updatedFiles.findIndex(f => f.id === fileId)
            if (fileIndex >= 0) {
              updatedFiles[fileIndex] = {
                ...updatedFiles[fileIndex],
                extractionStatus: data.status,
                extractionProgress: data.progress,
                extractionCurrentStep: data.currentStep,
                extractionMessage: data.message,
              }
              
              // Keep tracking if not complete or failed
              if (data.status !== 'complete' && data.status !== 'failed') {
                stillExtracting.add(fileId)
              }
            }
          }
        } catch (error) {
          console.error(`Failed to get progress for ${fileId}:`, error)
          stillExtracting.add(fileId)
        }
      }
      
      setFiles(updatedFiles)
      setExtractingIds(stillExtracting)
    }, 1000) // Check every 1 second for more responsive UI

    return () => clearInterval(interval)
  }, [extractingIds, files])

  const fetchFiles = async () => {
    // Prevent concurrent fetches - only allow one every 1 second
    const now = Date.now()
    if (now - lastFetchRef.current < 1000) {
      return
    }
    lastFetchRef.current = now

    try {
      setIsLoading(true)
      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:5000"
      console.log("[DEBUG] Fetching files from:", backendUrl)
      
      const response = await fetch(`${backendUrl}/api/knowledge/files?t=${now}`)
      
      if (!response.ok) {
        console.error("[DEBUG] Response not OK:", response.status, response.statusText)
        throw new Error(`HTTP ${response.status}`)
      }
      
      const data = await response.json()
      
      if (data.success) {
        // Log received files for debugging
        console.log("[DEBUG] Received files from backend:", data.files.map((f: RAGFile) => f.id))
        
        // Deduplicate files in frontend as well (belt and suspenders)
        const fileMap = new Map<string, RAGFile>()
        data.files.forEach((file: RAGFile) => {
          fileMap.set(file.id, file)
        })
        const uniqueFiles = Array.from(fileMap.values())
        
        console.log("[DEBUG] After deduplication:", uniqueFiles.map((f: RAGFile) => f.id))
        setFiles(uniqueFiles)
        
        // Check extraction status for files that were extracting
        if (extractingIds.size > 0) {
          const stillExtracting = new Set<string>()
          
          for (const fileId of extractingIds) {
            const file = data.files.find((f: RAGFile) => f.id === fileId)
            if (!file) continue
            
            // Check if extraction JSON exists
            try {
              const extractionCheck = await fetch(`${backendUrl}/api/knowledge/extraction-status/${fileId}`)
              const extractionData = await extractionCheck.json()
              
              if (extractionData.success && extractionData.extracted) {
                // Extraction complete, remove from tracking
                continue
              } else {
                stillExtracting.add(fileId)
              }
            } catch {
              stillExtracting.add(fileId)
            }
          }
          
          setExtractingIds(stillExtracting)
        }
      }
    } catch (error) {
      console.error("[DEBUG] Failed to fetch files:", error)
    } finally {
      setIsLoading(false)
    }
  }

  const handleAddFile = async () => {
    const input = document.createElement("input")
    input.type = "file"
    input.accept = ".pdf"
    input.onchange = async (e: any) => {
      const file = e.target.files?.[0]
      if (!file) return

      try {
        setIsUploading(true)
        const formData = new FormData()
        formData.append("file", file)

        const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:5000"
        const response = await fetch(`${backendUrl}/api/knowledge/upload`, {
          method: "POST",
          body: formData,
        })

        const data = await response.json()

        if (data.success) {
          // Add new file to list with pending extraction status
          const newFile = { ...data.file, extractionStatus: "processing" as const }
          setFiles((prev) => {
            // Deduplicate: use Map to ensure unique IDs
            const fileMap = new Map<string, RAGFile>()
            prev.forEach(f => fileMap.set(f.id, f))
            fileMap.set(newFile.id, newFile)
            return Array.from(fileMap.values())
          })
          
          // Track this file as being extracted
          setExtractingIds((prev) => new Set([...prev, data.file.id]))
        } else {
          alert("Failed to upload file: " + data.error)
        }
      } catch (error) {
        console.error("Upload failed:", error)
        alert("Failed to upload file")
      } finally {
        setIsUploading(false)
      }
    }
    input.click()
  }

  const handleDeleteFile = async (fileId: string) => {
    if (!confirm("Are you sure you want to delete this file?")) return

    try {
      setDeletingId(fileId)
      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:5000"
      const response = await fetch(`${backendUrl}/api/knowledge/files/${fileId}`, {
        method: "DELETE",
      })

      const data = await response.json()

      if (data.success) {
        setFiles((prev) => prev.filter((f) => f.id !== fileId))
      } else {
        alert("Failed to delete file: " + data.error)
      }
    } catch (error) {
      console.error("Delete failed:", error)
      alert("Failed to delete file")
    } finally {
      setDeletingId(null)
    }
  }

  const totalSize = files.reduce((sum, file) => {
    const sizeNum = parseFloat(file.size)
    return sum + sizeNum
  }, 0)

  return (
    <motion.div
      initial={{ opacity: 0, x: -20 }}
      animate={{ opacity: 1, x: 0 }}
      className="flex flex-col h-full"
    >
      {/* Header with Add Button */}
      <Card className="rounded border-border shrink-0">
        <CardHeader className="p-3">
          <div className="flex items-center justify-between gap-2">
            <div className="flex-1">
              <h2 className="text-sm font-semibold text-foreground">RAG Files</h2>
              <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground mt-1">
                Knowledge Base
              </p>
            </div>
            <Button
              onClick={handleAddFile}
              disabled={isUploading}
              size="sm"
              className="shrink-0 gap-1.5 h-8"
              variant="outline"
            >
              {isUploading ? (
                <Loader2 className="h-4 w-4 animate-spin" />
              ) : (
                <Plus className="h-4 w-4" />
              )}
              <span className="hidden sm:inline">{isUploading ? "Uploading..." : "Add"}</span>
            </Button>
          </div>
        </CardHeader>
      </Card>

      {/* Scrollable Files List */}
      <div className="flex-1 overflow-y-auto min-h-0 mt-3 space-y-2 pr-2">
        {isLoading ? (
          <div className="flex items-center justify-center h-20">
            <Loader2 className="h-5 w-5 animate-spin text-muted-foreground" />
          </div>
        ) : files.length === 0 ? (
          <Card className="rounded border-border">
            <CardContent className="p-4 text-center">
              <p className="text-xs text-muted-foreground">No files uploaded yet</p>
            </CardContent>
          </Card>
        ) : (
          files.map((file, index) => {
            const Icon = fileTypeIcons[file.type]
            const colorClass = fileTypeColors[file.type]
            // Create a truly unique key: use both id and position to ensure no duplicates
            // even if the same file appears multiple times in the array
            const uniqueKey = `${file.id}-${index}`

            return (
              <motion.div
                key={uniqueKey}
                initial={{ opacity: 0, y: 10 }}
                animate={{ opacity: 1, y: 0 }}
                transition={{ delay: index * 0.05 }}
              >
                <Card className={cn(
                  "overflow-hidden rounded border cursor-pointer transition-all hover:border-blue-500/50 hover:bg-blue-500/5 group",
                  selectedFileId === file.id 
                    ? "border-blue-500 bg-blue-500/10 border-l-2 border-l-blue-600"
                    : "border-border"
                )}>
                  <CardContent 
                    className="p-3"
                    onClick={() => onFileSelect?.(file)}
                  >
                    <div className="flex items-start gap-3">
                      {/* Icon */}
                      <div className={cn(
                        "flex h-9 w-9 shrink-0 items-center justify-center rounded border",
                        colorClass
                      )}>
                        <Icon className="h-4 w-4" />
                      </div>

                      {/* Content */}
                      <div className="flex-1 min-w-0">
                        <div className="flex items-center gap-2">
                          <h3 className="text-xs font-semibold text-foreground truncate">
                            {file.name}
                          </h3>
                          {extractingIds.has(file.id) && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono bg-amber-500/20 text-amber-700 border border-amber-500/30 shrink-0 whitespace-nowrap">
                              <Loader2 className="h-2.5 w-2.5 animate-spin" />
                              {file.extractionCurrentStep || 'Extracting'}
                            </span>
                          )}
                          {file.extractionStatus === 'failed' && (
                            <span className="inline-flex items-center gap-1 px-2 py-0.5 rounded text-[9px] font-mono bg-red-500/20 text-red-700 border border-red-500/30 shrink-0">
                              Failed
                            </span>
                          )}
                        </div>
                        
                        {/* Progress Bar */}
                        {extractingIds.has(file.id) && file.extractionProgress !== undefined && (
                          <div className="mt-2 space-y-1">
                            <div className="w-full h-1.5 bg-muted rounded-full overflow-hidden">
                              <motion.div
                                className="h-full bg-gradient-to-r from-amber-400 to-amber-600 rounded-full"
                                initial={{ width: 0 }}
                                animate={{ width: `${file.extractionProgress}%` }}
                                transition={{ duration: 0.3 }}
                              />
                            </div>
                            <div className="flex items-center justify-between gap-2">
                              <p className="font-mono text-[8px] text-muted-foreground">
                                {file.extractionMessage}
                              </p>
                              <p className="font-mono text-[8px] text-muted-foreground shrink-0">
                                {file.extractionProgress}%
                              </p>
                            </div>
                          </div>
                        )}
                        
                        <div className="mt-1 flex items-center justify-between gap-2">
                          <p className="font-mono text-[9px] text-muted-foreground">
                            {file.size}
                          </p>
                          <p className="font-mono text-[9px] text-muted-foreground">
                            {file.lastUpdated}
                          </p>
                        </div>
                      </div>

                      {/* Delete Button */}
                      <Button
                        onClick={() => handleDeleteFile(file.id)}
                        disabled={deletingId === file.id}
                        size="sm"
                        variant="ghost"
                        className="shrink-0 h-7 w-7 p-0 opacity-0 group-hover:opacity-100 transition-opacity"
                      >
                        {deletingId === file.id ? (
                          <Loader2 className="h-3 w-3 animate-spin" />
                        ) : (
                          <Trash2 className="h-3 w-3" />
                        )}
                      </Button>
                    </div>
                  </CardContent>
                </Card>
              </motion.div>
            )
          })
        )}
      </div>
    </motion.div>
  )
}
