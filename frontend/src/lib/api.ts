import type { AnimationResponse, SignSummary, TranslationResponse } from "@/types/animation"

const API_BASE = (import.meta.env.VITE_API_BASE_URL as string | undefined)?.replace(/\/$/, "") || "http://localhost:8000"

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
