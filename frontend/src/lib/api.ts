import { API_BASE } from "@/lib/apiConfig"
import type {
  AnimationResponse,
  ConversationDetail,
  ConversationMessageResponse,
  ConversationSummary,
  SignSummary,
  SpeechTranslationResponse,
  TranscriptionResponse,
  TranslationResponse,
} from "@/types/animation"

async function requestJson<T>(path: string, init?: RequestInit): Promise<T> {
  let response: Response
  try {
    response = await fetch(`${API_BASE}${path}`, init)
  } catch {
    throw new Error(`Cannot reach the SYNC backend at ${API_BASE}. Start the backend first.`)
  }

  if (!response.ok) {
    let detail = `Request failed (${response.status})`
    try {
      const body = await response.json()
      if (typeof body?.detail === "string") detail = body.detail
    } catch {
      // keep status message
    }
    throw new Error(detail)
  }

  return (await response.json()) as T
}

export function fetchSigns(): Promise<SignSummary[]> {
  return requestJson<SignSummary[]>("/signs")
}

export function fetchSpeechConfig(): Promise<{ provider: string; configured: boolean; model?: string | null; language?: string | null }> {
  return requestJson("/speech/config")
}

export function fetchHealth(): Promise<{ status: string }> {
  return requestJson("/health")
}

export function translateText(text: string): Promise<TranslationResponse> {
  return requestJson<TranslationResponse>("/translate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  })
}

export function fetchAnimation(label: string, recordingId?: string): Promise<AnimationResponse> {
  const params = new URLSearchParams()
  if (recordingId) params.set("recording_id", recordingId)
  const query = params.toString() ? `?${params.toString()}` : ""
  return requestJson<AnimationResponse>(`/signs/${encodeURIComponent(label)}/animation${query}`)
}

export function translateSpeechText(text: string): Promise<SpeechTranslationResponse> {
  return requestJson<SpeechTranslationResponse>("/speech/translate", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ text }),
  })
}

export async function transcribeAudio(file: File, language?: string): Promise<TranscriptionResponse> {
  const form = new FormData()
  form.append("file", file)
  const params = new URLSearchParams()
  if (language) params.set("language", language)
  const query = params.toString() ? `?${params.toString()}` : ""
  return requestJson<TranscriptionResponse>(`/audio/transcribe${query}`, { method: "POST", body: form })
}

export async function translateVoiceNote(file: File, language?: string): Promise<SpeechTranslationResponse> {
  const form = new FormData()
  form.append("file", file)
  const params = new URLSearchParams()
  if (language) params.set("language", language)
  const query = params.toString() ? `?${params.toString()}` : ""
  return requestJson<SpeechTranslationResponse>(`/voice-notes/translate${query}`, { method: "POST", body: form })
}

export async function listConversations(): Promise<ConversationSummary[]> {
  const data = await requestJson<{ conversations: ConversationSummary[] }>("/conversations")
  return data.conversations
}

export function createConversation(title?: string): Promise<ConversationSummary> {
  return requestJson<ConversationSummary>("/conversations", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(title ? { title } : {}),
  })
}

export function getConversation(conversationId: string): Promise<ConversationDetail> {
  return requestJson<ConversationDetail>(`/conversations/${encodeURIComponent(conversationId)}`)
}

export function renameConversation(conversationId: string, title: string): Promise<ConversationSummary> {
  return requestJson<ConversationSummary>(`/conversations/${encodeURIComponent(conversationId)}`, {
    method: "PATCH",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ title }),
  })
}

export function deleteConversation(conversationId: string): Promise<{ deleted: boolean; id: string }> {
  return requestJson<{ deleted: boolean; id: string }>(`/conversations/${encodeURIComponent(conversationId)}`, {
    method: "DELETE",
  })
}

export function postConversationMessage(
  conversationId: string,
  payload: { text?: string; file?: File; language?: string },
): Promise<ConversationMessageResponse> {
  const form = new FormData()
  if (payload.text) form.append("text", payload.text)
  if (payload.file) form.append("file", payload.file)
  if (payload.language) form.append("language", payload.language)
  return requestJson<ConversationMessageResponse>(
    `/conversations/${encodeURIComponent(conversationId)}/messages`,
    { method: "POST", body: form },
  )
}
