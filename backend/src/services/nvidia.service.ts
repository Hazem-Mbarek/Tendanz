import axios, { AxiosError } from "axios"
import { config } from "../config"

export interface ChatMessage {
  role: "system" | "user" | "assistant"
  content: string
}

export class NVIDIAService {
  private apiKey: string
  private baseUrl: string
  private model: string

  constructor() {
    if (!config.nvidia.apiKey) {
      throw new Error("NVIDIA_API_KEY is not configured")
    }
    this.apiKey = config.nvidia.apiKey
    this.baseUrl = config.nvidia.baseUrl
    this.model = config.nvidia.model
  }

  async sendMessage(userMessage: string, systemPrompt?: string): Promise<string> {
    console.log("[NVIDIA] === START sendMessage ===")
    console.log("[NVIDIA] User message:", userMessage.substring(0, 100))
    console.log("[NVIDIA] System prompt provided:", !!systemPrompt)
    
    const messages: ChatMessage[] = []
    
    // Add system prompt if provided
    if (systemPrompt) {
      messages.push({
        role: "system",
        content: systemPrompt,
      })
      console.log("[NVIDIA] System prompt length:", systemPrompt.length)
    }
    
    messages.push({
      role: "user",
      content: userMessage,
    })

    console.log("[NVIDIA] Model:", this.model)
    console.log("[NVIDIA] Base URL:", this.baseUrl)
    console.log("[NVIDIA] API Key configured:", !!this.apiKey)

    try {
      const requestPayload = {
        model: this.model,
        messages,
        temperature: 1,
        top_p: 0.95,
        max_tokens: 16384,
      }
      
      console.log("[NVIDIA] Request payload:", JSON.stringify(requestPayload, null, 2))
      
      const response = await axios.post(
        `${this.baseUrl}/chat/completions`,
        requestPayload,
        {
          headers: {
            "Content-Type": "application/json",
            Authorization: `Bearer ${this.apiKey}`,
          },
          timeout: 120000,
        }
      )

      console.log("[NVIDIA] Response status:", response.status)
      console.log("[NVIDIA] Response data received")
      
      const content = response.data?.choices?.[0]?.message?.content
      if (!content) {
        console.error("[NVIDIA] No content in response:", response.data)
        throw new Error("No content returned from NVIDIA API")
      }

      console.log("[NVIDIA] Response content length:", content.length)
      console.log("[NVIDIA] === END sendMessage ===")
      
      return content
    } catch (error) {
      console.error("[NVIDIA] === ERROR ===")
      
      if (axios.isAxiosError(error)) {
        const axiosError = error as AxiosError<any>
        console.error("[NVIDIA] Status:", axiosError.response?.status)
        console.error("[NVIDIA] Data:", JSON.stringify(axiosError.response?.data, null, 2))
        console.error("[NVIDIA] Message:", axiosError.message)
        
        const errorMsg = 
          axiosError.response?.data?.error?.message ||
          axiosError.response?.data?.error ||
          axiosError.response?.data?.detail ||
          axiosError.response?.data?.message ||
          `HTTP ${axiosError.response?.status}: ${axiosError.message}`
        
        throw new Error(errorMsg)
      }

      if (error instanceof Error) {
        console.error("[NVIDIA] Error:", error.message)
        throw error
      }

      console.error("[NVIDIA] Unknown error:", error)
      throw new Error(String(error))
    }
  }
}
