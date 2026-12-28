"use client"

import React, { createContext, useContext, useState, useCallback } from "react"

// ─── Types ────────────────────────────────────────────────────────
export interface Message {
  id: string
  text: string
  sender: "client" | "server"
  timestamp: Date
}

export interface ClientContact {
  id: string
  company: string
  name: string
  email: string
  phone: string
  city: string
  country: string
}

export interface AgentState {
  messages: Message[]
  selectedContact: ClientContact | null
}

export interface AgentStoreState {
  /** Messages and state keyed by agent slug */
  agents: Record<string, AgentState>
}

export interface AgentStoreActions {
  /** Get state for a specific agent and optional file */
  getAgentState: (slug: string, fileId?: string) => AgentState
  /** Add a single message to an agent's conversation */
  addMessage: (slug: string, message: Message, fileId?: string) => void
  /** Replace all messages for an agent */
  setMessages: (slug: string, messages: Message[], fileId?: string) => void
  /** Set the selected contact for an agent */
  setSelectedContact: (slug: string, contact: ClientContact | null, fileId?: string) => void
  /** Clear all data for an agent */
  clearAgentData: (slug: string, fileId?: string) => void
}

const defaultAgentState: AgentState = {
  messages: [],
  selectedContact: null,
}

// ─── Context ──────────────────────────────────────────────────────
const AgentStoreContext = createContext<(AgentStoreState & AgentStoreActions) | null>(null)

// ─── Provider ─────────────────────────────────────────────────────
export function AgentStoreProvider({ children }: { children: React.ReactNode }) {
  const [agents, setAgents] = useState<Record<string, AgentState>>({})

  // Create a composite key from slug and optional fileId
  const getKey = (slug: string, fileId?: string) => fileId ? `${slug}:${fileId}` : slug

  const getAgentState = useCallback((slug: string, fileId?: string): AgentState => {
    const key = getKey(slug, fileId)
    return agents[key] || { ...defaultAgentState }
  }, [agents])

  const addMessage = useCallback((agentSlug: string, message: Message, fileId?: string) => {
    const key = getKey(agentSlug, fileId)
    setAgents(prev => {
      const currentMessages = prev[key]?.messages || []
      return {
        ...prev,
        [key]: {
          ...(prev[key] || { ...defaultAgentState }),
          messages: [...currentMessages, message],
        },
      }
    })
  }, [getKey])

  const setMessages = useCallback((slug: string, messages: Message[], fileId?: string) => {
    const key = getKey(slug, fileId)
    setAgents(prev => ({
      ...prev,
      [key]: {
        ...(prev[key] || { ...defaultAgentState }),
        messages,
      },
    }))
  }, [getKey])

  const setSelectedContact = useCallback((slug: string, contact: ClientContact | null, fileId?: string) => {
    const key = getKey(slug, fileId)
    setAgents(prev => ({
      ...prev,
      [key]: {
        ...(prev[key] || { ...defaultAgentState }),
        selectedContact: contact,
      },
    }))
  }, [getKey])

  const clearAgentData = useCallback((slug: string, fileId?: string) => {
    const key = getKey(slug, fileId)
    setAgents(prev => ({
      ...prev,
      [key]: { ...defaultAgentState },
    }))
  }, [getKey])

  const value: AgentStoreState & AgentStoreActions = {
    agents,
    getAgentState,
    addMessage,
    setMessages,
    setSelectedContact,
    clearAgentData,
  }

  return (
    <AgentStoreContext.Provider value={value}>
      {children}
    </AgentStoreContext.Provider>
  )
}

// ─── Hook ─────────────────────────────────────────────────────────
export function useAgentStore() {
  const ctx = useContext(AgentStoreContext)
  if (!ctx) {
    throw new Error("useAgentStore must be used within an AgentStoreProvider")
  }
  return ctx
}
