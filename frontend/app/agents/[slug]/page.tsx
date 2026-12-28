"use client"

import { use, useState, useCallback } from "react"
import { motion } from "framer-motion"
import { notFound } from "next/navigation"
import Link from "next/link"
import { agents } from "@/lib/mock-data"
import { useAgentStore } from "@/lib/agent-store"
import { RAGFiles, type RAGFile } from "@/components/dashboard/rag-files"
import { ExternalAgentTester } from "@/components/dashboard/external-agent-tester"
import { Button } from "@/components/ui/button"
import { ChevronLeft, ChevronRight } from "lucide-react"

interface AgentPageProps {
  params: Promise<{ slug: string }>
}

interface Message {
  id: string
  text: string
  sender: "client" | "server"
  timestamp: Date
}

export default function AgentPage({ params }: AgentPageProps) {
  const { slug } = use(params)
  const agentIndex = agents.findIndex(a => a.slug === slug)
  const agent = agents[agentIndex]

  // ── File selection state ──────────────────────────────
  const [selectedFile, setSelectedFile] = useState<RAGFile | null>(null)

  // ── Shared agent state ────────────────────────────────
  const agentStore = useAgentStore()
  const agentState = agentStore.getAgentState(slug, selectedFile?.id)
  const messages = agentState.messages

  const handleAddMessage = useCallback((msg: Message) => {
    agentStore.addMessage(slug, msg, selectedFile?.id)
  }, [slug, agentStore, selectedFile?.id])

  const handleFileSelect = useCallback((file: RAGFile) => {
    setSelectedFile(file)
  }, [])

  if (!agent) {
    notFound()
  }

  const prevAgent = agentIndex > 0 ? agents[agentIndex - 1] : null
  const nextAgent = agentIndex < agents.length - 1 ? agents[agentIndex + 1] : null

  return (
    <div className="flex h-[calc(100vh-3.5rem)] flex-col">
      {/* Header with Navigation */}
      <motion.div
        initial={{ opacity: 0 }}
        animate={{ opacity: 1 }}
        className="flex shrink-0 items-center justify-between border-b border-border px-6 py-3"
      >
        <div className="flex items-center gap-3">
          <Link href="/">
            <Button variant="ghost" size="sm" className="h-8 gap-1.5 rounded-md px-3 text-sm">
              <ChevronLeft className="h-4 w-4" />
              Overview
            </Button>
          </Link>
          <div className="h-4 w-px bg-border" />
          <div>
            <h1 className="text-base font-semibold">{agent.name}</h1>
            <p className="font-mono text-[10px] uppercase tracking-wider text-muted-foreground">{agent.role}</p>
          </div>
        </div>

        <div className="flex items-center gap-1">
          {prevAgent && (
            <Link href={`/agents/${prevAgent.slug}`}>
              <Button variant="ghost" size="sm" className="h-8 gap-1.5 rounded-md px-3 text-sm">
                <ChevronLeft className="h-4 w-4" />
                <span className="hidden sm:inline">{prevAgent.name}</span>
              </Button>
            </Link>
          )}
          {nextAgent && (
            <Link href={`/agents/${nextAgent.slug}`}>
              <Button variant="ghost" size="sm" className="h-8 gap-1.5 rounded-md px-3 text-sm">
                <span className="hidden sm:inline">{nextAgent.name}</span>
                <ChevronRight className="h-3 w-3" />
              </Button>
            </Link>
          )}
        </div>
      </motion.div>

      <div className="grid flex-1 grid-cols-1 gap-4 overflow-hidden p-4 lg:grid-cols-12">
        {/* Left Panel - RAG Files */}
        <motion.div
          initial={{ opacity: 0, x: -10 }}
          animate={{ opacity: 1, x: 0 }}
          className="overflow-y-auto lg:col-span-3"
        >
          <RAGFiles 
            onFileSelect={handleFileSelect}
            selectedFileId={selectedFile?.id}
          />
        </motion.div>

        {/* Center Panel - Chat Interface */}
        <motion.div
          initial={{ opacity: 0, y: 10 }}
          animate={{ opacity: 1, y: 0 }}
          transition={{ delay: 0.05 }}
          className="overflow-y-auto lg:col-span-9"
        >
          <ExternalAgentTester 
            externalMessages={messages} 
            onAddMessage={handleAddMessage}
            selectedFileId={selectedFile?.id}
            selectedFileName={selectedFile?.name}
          />
        </motion.div>
      </div>
    </div>
  )
}
