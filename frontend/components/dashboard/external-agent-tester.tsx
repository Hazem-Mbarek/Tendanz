"use client"

import { useState } from "react"
import { Card, CardContent, CardHeader } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Button } from "@/components/ui/button"
import { MessageSquare } from "lucide-react"
import { MarkdownRenderer } from "@/components/markdown-renderer"

interface Message {
  id: string
  text: string
  sender: "client" | "server"
  timestamp: Date
}

interface ExternalAgentTesterProps {
  externalMessages: Message[]
  onAddMessage: (msg: Message) => void
  selectedFileId?: string | null
  selectedFileName?: string | null
}

export function ExternalAgentTester({ 
  externalMessages, 
  onAddMessage,
  selectedFileId,
  selectedFileName,
}: ExternalAgentTesterProps) {
  const [clientInput, setClientInput] = useState("")
  const [isLoading, setIsLoading] = useState(false)

  const handleClientSend = async () => {
    if (!clientInput.trim()) return
    
    // If no file selected, show a warning
    if (!selectedFileId) {
      alert("Please select a file from the left panel to start chatting")
      return
    }
    
    console.log("[EXTERNAL-TESTER] Sending message:", clientInput)
    console.log("[EXTERNAL-TESTER] Selected file:", selectedFileId)
    
    const newMessage: Message = {
      id: Date.now().toString(),
      text: clientInput,
      sender: "client",
      timestamp: new Date(),
    }
    
    onAddMessage(newMessage)
    const userMessage = clientInput
    setClientInput("")
    setIsLoading(true)

    try {
      const backendUrl = process.env.NEXT_PUBLIC_BACKEND_URL || "http://localhost:5000"
      const requestBody = { 
        message: userMessage,
        use_rag: true,
        file_id: selectedFileId,
      }
      console.log("[EXTERNAL-TESTER] Request body:", requestBody)
      
      const response = await fetch(`${backendUrl}/api/chat/external`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(requestBody),
      })

      if (!response.ok) {
        const error = await response.json()
        throw new Error(error.error || "Failed to get response")
      }
      
      const data = await response.json()
      
      const serverResponse: Message = {
        id: (Date.now() + 1).toString(),
        text: data.message || "No response",
        sender: "server",
        timestamp: new Date(),
      }
      onAddMessage(serverResponse)
    } catch (error) {
      const errorMsg = error instanceof Error ? error.message : "Error communicating with server"
      const errorMessage: Message = {
        id: (Date.now() + 1).toString(),
        text: `Error: ${errorMsg}`,
        sender: "server",
        timestamp: new Date(),
      }
      onAddMessage(errorMessage)
    } finally {
      setIsLoading(false)
    }
  }

  return (
    <Card className="flex h-full flex-col overflow-hidden rounded border-border">
      <CardHeader className="shrink-0 border-b border-border p-3">
        <div className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <MessageSquare className="h-4 w-4 text-blue-500" />
            <div>
              <span className="font-mono text-[10px] font-medium uppercase tracking-wider text-muted-foreground">
                Chat Interface
              </span>
              {selectedFileName ? (
                <p className="text-[10px] text-blue-600 font-semibold mt-0.5">
                  {selectedFileName}
                </p>
              ) : (
                <p className="text-[10px] text-muted-foreground italic mt-0.5">
                  Select a file to start chatting
                </p>
              )}
            </div>
          </div>
        </div>
      </CardHeader>
      <CardContent className="flex-1 flex flex-col overflow-hidden p-0">
        {/* Messages Display */}
        <div className="flex-1 overflow-y-auto p-4">
          {externalMessages.length === 0 ? (
            <div className="flex items-center justify-center h-full">
              <p className="font-mono text-xs text-muted-foreground text-center">
                Start a conversation by typing a message below
              </p>
            </div>
          ) : (
            externalMessages.map((msg) => (
              <div
                key={msg.id}
                className="flex w-full mb-4"
              >
                <div
                  className={msg.sender === "client" ? "ml-auto" : "mr-auto"}
                  style={{maxWidth: "75%"}}
                >
                  <div
                    className={
                      msg.sender === "client"
                        ? "rounded-lg border border-blue-500/30 bg-blue-500/10 px-4 py-2.5"
                        : "rounded-lg border border-border bg-muted/30 px-4 py-2.5"
                    }
                  >
                    <div className="text-xs">
                      {msg.sender === "client" ? (
                        <p className="text-foreground leading-relaxed">{msg.text}</p>
                      ) : (
                        <MarkdownRenderer content={msg.text} />
                      )}
                    </div>
                    <p className="text-[9px] text-muted-foreground mt-1.5">
                      {msg.timestamp.toLocaleTimeString()}
                    </p>
                  </div>
                </div>
              </div>
            ))
          )}
          {isLoading && (
            <div className="flex justify-start items-center gap-2 mb-4">
              <div className="rounded-lg border border-border bg-muted/30 px-4 py-2.5">
                <p className="text-xs text-muted-foreground">Thinking...</p>
              </div>
            </div>
          )}
        </div>

        {/* Input Area */}
        <div className="shrink-0 border-t border-border p-4 space-y-2">
          <div className="flex gap-2">
            <Input
              placeholder={selectedFileId ? "Type your message..." : "Select a file first..."}
              value={clientInput}
              onChange={(e) => setClientInput(e.target.value)}
              onKeyPress={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault()
                  handleClientSend()
                }
              }}
              disabled={isLoading || !selectedFileId}
              className="text-xs"
            />
            <Button
              onClick={handleClientSend}
              disabled={!clientInput.trim() || isLoading || !selectedFileId}
              size="sm"
            >
              {isLoading ? "..." : "Send"}
            </Button>
          </div>
        </div>
      </CardContent>
    </Card>
  )
}
