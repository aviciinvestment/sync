import { useCallback, useEffect, useRef, useState } from "react"
import { useSearchParams } from "react-router-dom"
import {
  AlertTriangle,
  FileAudio,
  Loader2,
  Mic,
  Pause,
  Play,
  Plus,
  RotateCcw,
  SendHorizonal,
  Sparkles,
  Square,
  SquarePen,
  Trash2,
  Upload,
  X,
} from "lucide-react"
import { AppShell } from "@/components/layout/AppShell"
import { Button } from "@/components/ui/button"
import { LandmarkViewer } from "@/components/landmark/LandmarkViewer"
import { useAnimationPlayback } from "@/hooks/useAnimationPlayback"
import {
  createConversation,
  fetchAnimation,
  fetchSigns,
  getConversation,
  postConversationMessage,
} from "@/lib/api"
import { loadSettings } from "@/lib/settings"
import type { AppSettings } from "@/lib/settings"
import type {
  AnimationResponse,
  ConversationMessage,
  SignSummary,
  SignUnit,
  TranslationResponse,
} from "@/types/animation"

interface PendingAudio {
  blob: Blob
  url: string
  mime: string
  fileName: string
  durationSec: number
}

interface SequenceItem {
  unit: SignUnit
  animation: AnimationResponse
}

function pickMimeType(): string {
  if (typeof MediaRecorder === "undefined") return ""
  for (const c of ["audio/webm;codecs=opus", "audio/webm", "audio/ogg;codecs=opus", "audio/mp4"]) {
    if (MediaRecorder.isTypeSupported(c)) return c
  }
  return ""
}

function extForMime(mime: string): string {
  if (mime.includes("mp4") || mime.includes("m4a")) return "m4a"
  if (mime.includes("ogg")) return "ogg"
  if (mime.includes("wav")) return "wav"
  return "webm"
}

function fmtTime(sec: number): string {
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
}

export function Home() {
  const [searchParams, setSearchParams] = useSearchParams()
  const activeParamId = searchParams.get("conversation")

  const [settings] = useState<AppSettings>(() => loadSettings())
  const [conversationId, setConversationId] = useState<string | null>(activeParamId)
  const [conversationTitle, setConversationTitle] = useState<string>("New translation")
  const [messages, setMessages] = useState<ConversationMessage[]>([])
  const [loadingConversation, setLoadingConversation] = useState(false)
  const [supportedSigns, setSupportedSigns] = useState<SignSummary[]>([])

  const [text, setText] = useState("")
  const [sending, setSending] = useState(false)
  const [error, setError] = useState<string | null>(null)
  const [showPlus, setShowPlus] = useState(false)

  const [recording, setRecording] = useState(false)
  const [recordSeconds, setRecordSeconds] = useState(0)
  const [pendingAudio, setPendingAudio] = useState<PendingAudio | null>(null)
  const [waveBars, setWaveBars] = useState<number[]>(() => Array(24).fill(6))

  const [sequence, setSequence] = useState<SequenceItem[]>([])
  const [sequenceIndex, setSequenceIndex] = useState(0)
  const [activeAnim, setActiveAnim] = useState<AnimationResponse | null>(null)
  const [animLoadingId, setAnimLoadingId] = useState<string | null>(null)

  const recorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)
  const startedRef = useRef(0)
  const fileInputRef = useRef<HTMLInputElement | null>(null)
  const listRef = useRef<HTMLDivElement | null>(null)
  const audioCtxRef = useRef<AudioContext | null>(null)
  const analyserRef = useRef<AnalyserNode | null>(null)
  const rafRef = useRef<number | null>(null)
  const autoPlayRef = useRef(false)
  const sequenceRef = useRef<SequenceItem[]>([])
  const sequenceIndexRef = useRef(0)

  useEffect(() => {
    sequenceRef.current = sequence
    sequenceIndexRef.current = sequenceIndex
  }, [sequence, sequenceIndex])

  const handlePlaybackEnded = useCallback(() => {
    const list = sequenceRef.current
    const idx = sequenceIndexRef.current
    if (idx < list.length - 1) {
      const next = idx + 1
      sequenceIndexRef.current = next
      autoPlayRef.current = true
      setSequenceIndex(next)
      setActiveAnim(list[next].animation)
    }
  }, [])

  const playback = useAnimationPlayback(activeAnim, { onEnded: handlePlaybackEnded })
  const { setSpeed, reset: resetPlayback, play: playAnim } = playback

  useEffect(() => {
    setSpeed(settings.playbackSpeed)
  }, [settings.playbackSpeed, setSpeed])

  useEffect(() => {
    if (autoPlayRef.current && activeAnim) {
      autoPlayRef.current = false
      resetPlayback()
      playAnim()
    }
  }, [activeAnim, resetPlayback, playAnim])

  useEffect(() => {
    fetchSigns()
      .then((signs) => setSupportedSigns(signs.filter((s) => s.supported)))
      .catch(() => {
        // non-fatal on home load
      })
  }, [])

  useEffect(() => {
    if (!activeParamId) {
      setConversationId(null)
      setConversationTitle("New translation")
      setMessages([])
      setSequence([])
      setActiveAnim(null)
      setError(null)
      return
    }
    if (activeParamId === conversationId && messages.length > 0) return

    let cancelled = false
    setLoadingConversation(true)
    setError(null)
    getConversation(activeParamId)
      .then((detail) => {
        if (cancelled) return
        setConversationId(detail.id)
        setConversationTitle(detail.title)
        setMessages(detail.messages)
        setSequence([])
        setSequenceIndex(0)
        setActiveAnim(null)
      })
      .catch((err) => {
        if (cancelled) return
        setError(err instanceof Error ? err.message : "Could not load conversation.")
      })
      .finally(() => {
        if (!cancelled) setLoadingConversation(false)
      })
    return () => {
      cancelled = true
    }
  }, [activeParamId])

  useEffect(() => {
    const el = listRef.current
    if (el) el.scrollTo({ top: el.scrollHeight, behavior: "smooth" })
  }, [messages.length, sending, pendingAudio])

  const stopMeter = useCallback(() => {
    if (rafRef.current) {
      cancelAnimationFrame(rafRef.current)
      rafRef.current = null
    }
    if (audioCtxRef.current) {
      audioCtxRef.current.close().catch(() => {})
      audioCtxRef.current = null
    }
    analyserRef.current = null
    setWaveBars(Array(24).fill(6))
  }, [])

  const cleanupRecording = useCallback(() => {
    if (timerRef.current) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
    stopMeter()
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }, [stopMeter])

  useEffect(() => {
    return () => cleanupRecording()
  }, [cleanupRecording])

  useEffect(() => {
    return () => {
      if (pendingAudio?.url) URL.revokeObjectURL(pendingAudio.url)
    }
  }, [pendingAudio])

  const startMeter = (stream: MediaStream) => {
    try {
      const Ctx = window.AudioContext || (window as unknown as { webkitAudioContext?: typeof AudioContext }).webkitAudioContext
      if (!Ctx) return
      const ctx = new Ctx()
      const source = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 128
      analyser.smoothingTimeConstant = 0.8
      source.connect(analyser)
      audioCtxRef.current = ctx
      analyserRef.current = analyser
      const data = new Uint8Array(analyser.frequencyBinCount)
      const tick = () => {
        const a = analyserRef.current
        if (!a) return
        a.getByteFrequencyData(data)
        const bars: number[] = []
        const step = Math.max(1, Math.floor(data.length / 24))
        for (let i = 0; i < 24; i++) {
          let sum = 0
          for (let j = 0; j < step; j++) sum += data[i * step + j] || 0
          const avg = sum / step
          bars.push(Math.max(5, Math.min(30, (avg / 255) * 30)))
        }
        setWaveBars(bars)
        rafRef.current = requestAnimationFrame(tick)
      }
      rafRef.current = requestAnimationFrame(tick)
    } catch {
      // meter is decorative
    }
  }

  const startNewConversation = () => {
    setConversationId(null)
    setConversationTitle("New translation")
    setMessages([])
    setSequence([])
    setSequenceIndex(0)
    setActiveAnim(null)
    setError(null)
    setText("")
    if (pendingAudio?.url) URL.revokeObjectURL(pendingAudio.url)
    setPendingAudio(null)
    setSearchParams({}, { replace: true })
  }

  const loadAnimationSequence = useCallback(
    async (translation: TranslationResponse, messageId?: string, autoPlay = true) => {
      const playable = translation.sign_units.filter((u) => u.label && u.recording_id)
      if (playable.length === 0) return
      if (messageId) setAnimLoadingId(messageId)
      setError(null)
      try {
        const items: SequenceItem[] = []
        for (const unit of playable) {
          const anim = await fetchAnimation(unit.label!, unit.recording_id ?? undefined)
          items.push({ unit, animation: anim })
        }
        if (items.length > 0) {
          setSequence(items)
          setSequenceIndex(0)
          autoPlayRef.current = autoPlay
          setActiveAnim(items[0].animation)
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Could not load sign animation.")
      } finally {
        setAnimLoadingId(null)
      }
    },
    [],
  )

  const submitPayload = async (payload: { text?: string; file?: File }) => {
    if (sending) return
    setSending(true)
    setError(null)
    try {
      let targetId = conversationId
      if (!targetId) {
        const created = await createConversation()
        targetId = created.id
        setConversationId(targetId)
        setConversationTitle(created.title)
        setSearchParams({ conversation: targetId }, { replace: true })
      }
      const res = await postConversationMessage(targetId, payload)
      setMessages((prev) => {
        if (prev.length === 0) {
          const label = res.message.transcript_text || res.message.input_text || ""
          if (label) {
            const clean = label.trim().replace(/\s+/g, " ")
            setConversationTitle(clean.length > 60 ? `${clean.slice(0, 60)}...` : clean)
          }
        }
        return [...prev, res.message]
      })
      if (settings.showSignOutput && res.translation.sign_units.length > 0) {
        await loadAnimationSequence(res.translation, res.message.id, true)
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Translation failed. Check backend connection.")
    } finally {
      setSending(false)
    }
  }

  const handleSendText = async (override?: string) => {
    const value = (override ?? text).trim()
    if (!value || sending) return
    if (!override) setText("")
    await submitPayload({ text: value })
  }

  const startRecording = async () => {
    setError(null)
    if (!window.isSecureContext) {
      setError("Microphone requires localhost or HTTPS.")
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setError("Microphone recording is not supported in this browser/device.")
      return
    }
    if (typeof MediaRecorder === "undefined") {
      setError("Audio recording is unavailable. Use audio upload instead.")
      return
    }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      streamRef.current = stream
      startMeter(stream)
      const mime = pickMimeType()
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      chunksRef.current = []
      rec.ondataavailable = (e) => {
        if (e.data?.size > 0) chunksRef.current.push(e.data)
      }
      rec.onerror = () => {
        setError("Recording failed. Please try again.")
        setRecording(false)
        cleanupRecording()
      }
      rec.onstop = () => {
        cleanupRecording()
        const actualMime = rec.mimeType || mime || "audio/webm"
        const blob = new Blob(chunksRef.current, { type: actualMime })
        if (!blob.size) {
          setError("No audio was captured. Try again.")
          return
        }
        const durationSec = Math.max(1, Math.round((Date.now() - startedRef.current) / 1000))
        const ext = extForMime(actualMime)
        const fileName = `voice-note.${ext}`
        if (settings.autoTranscribe) {
          const file = new File([blob], fileName, { type: actualMime })
          void submitPayload({ file })
        } else {
          const url = URL.createObjectURL(blob)
          setPendingAudio((prev) => {
            if (prev?.url) URL.revokeObjectURL(prev.url)
            return { blob, url, mime: actualMime, fileName, durationSec }
          })
        }
      }
      recorderRef.current = rec
      rec.start(250)
      startedRef.current = Date.now()
      setRecordSeconds(0)
      setRecording(true)
      timerRef.current = window.setInterval(
        () => setRecordSeconds(Math.floor((Date.now() - startedRef.current) / 1000)),
        250,
      )
    } catch (e) {
      cleanupRecording()
      const err = e as DOMException
      if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
        setError("Microphone permission denied. Allow microphone access and retry.")
      } else if (err?.name === "NotFoundError") {
        setError("No microphone found on this device.")
      } else {
        setError(err?.message || "Could not access microphone.")
      }
    }
  }

  const stopRecording = () => {
    const r = recorderRef.current
    if (r && r.state !== "inactive") {
      try {
        r.stop()
      } catch {
        cleanupRecording()
      }
    }
    recorderRef.current = null
    setRecording(false)
  }

  const discardPending = () => {
    setPendingAudio((prev) => {
      if (prev?.url) URL.revokeObjectURL(prev.url)
      return null
    })
    setRecordSeconds(0)
  }

  const sendPending = async () => {
    if (!pendingAudio) return
    const file = new File([pendingAudio.blob], pendingAudio.fileName, { type: pendingAudio.mime })
    discardPending()
    await submitPayload({ file })
  }

  const onPickFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]
    e.target.value = ""
    setShowPlus(false)
    if (!f) return
    void submitPayload({ file: f })
  }

  const closeAnimation = () => {
    resetPlayback()
    setActiveAnim(null)
    setSequence([])
    setSequenceIndex(0)
  }

  const currentUnit = sequence[sequenceIndex]?.unit

  return (
    <AppShell fixedHeight>
      <div className="mx-auto flex h-full w-full max-w-3xl flex-col px-3 pt-3 pb-[calc(5.25rem+env(safe-area-inset-bottom,0px))] md:px-6 md:pt-5 md:pb-5">
        {/* Header */}
        <header className="flex shrink-0 items-center justify-between gap-3 pb-3">
          <div className="flex min-w-0 items-center gap-2.5">
            <span className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-primary text-sm font-extrabold text-white shadow-sm shadow-primary/20 md:hidden">
              S
            </span>
            <div className="min-w-0">
              <h1 className="truncate text-base font-extrabold leading-tight tracking-tight text-foreground md:text-lg">
                {conversationTitle}
              </h1>
              <p className="truncate text-[11px] text-muted-foreground">
                English → Nigerian Sign Language · Context-aware
              </p>
            </div>
          </div>

          <button
            onClick={startNewConversation}
            className="inline-flex shrink-0 items-center gap-1.5 rounded-full bg-white px-3.5 py-2 text-xs font-semibold text-foreground shadow-sm ring-1 ring-black/5 transition hover:bg-secondary hover:text-primary"
            aria-label="Start new conversation"
          >
            <SquarePen className="h-3.5 w-3.5" />
            <span>New</span>
          </button>
        </header>

        {/* Conversation stream */}
        <div
          ref={listRef}
          className="min-h-0 flex-1 space-y-4 overflow-y-auto rounded-[28px] bg-white/80 p-3.5 shadow-sm ring-1 ring-black/5 md:p-5"
        >
          {loadingConversation ? (
            <div className="flex h-full items-center justify-center py-16 text-sm text-muted-foreground">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-primary" />
              Loading conversation...
            </div>
          ) : messages.length === 0 ? (
            <div className="flex min-h-full flex-col items-center justify-center px-2 py-8 text-center">
              <div className="flex h-14 w-14 items-center justify-center rounded-3xl bg-secondary text-primary">
                <Sparkles className="h-7 w-7" />
              </div>
              <h2 className="mt-4 text-lg font-extrabold text-foreground">
                Translate English to NSL
              </h2>
              <p className="mt-1.5 max-w-sm text-xs leading-5 text-muted-foreground">
                Type English text, record speech, or upload a voice note. Each conversation keeps its own
                context to resolve pronouns and ambiguous words before generating NSL glosses.
              </p>

              {supportedSigns.length > 0 && (
                <div className="mt-5 w-full max-w-md">
                  <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
                    Try a recorded sign
                  </p>
                  <div className="mt-2.5 flex flex-wrap justify-center gap-2">
                    {supportedSigns.slice(0, 6).map((sign) => (
                      <button
                        key={sign.label}
                        onClick={() => void handleSendText(sign.phrase)}
                        className="rounded-full bg-background px-3.5 py-1.5 text-xs font-semibold text-foreground ring-1 ring-black/5 transition hover:bg-secondary hover:text-primary"
                      >
                        {sign.phrase}
                      </button>
                    ))}
                  </div>
                </div>
              )}

              <p className="mt-5 max-w-sm text-[11px] leading-4 text-muted-foreground">
                SYNC is a translation tool, not a general chatbot. Unsupported words are clearly marked and
                never fabricated.
              </p>
            </div>
          ) : (
            messages.map((msg) => {
              const userText = msg.transcript_text || msg.input_text || ""
              const isAudio = Boolean(msg.audio_file_name)
              const interp = msg.interpretation
              const tr = msg.translation
              const ctxRes = tr?.context_resolution
              const contextApplied = Boolean(interp?.context_used || ctxRes?.context_used)
              const resolvedRefs = ctxRes?.resolved_references ?? interp?.resolved_references ?? []
              const ambiguities = interp?.ambiguities ?? ctxRes?.ambiguities ?? []
              const glossSeq = tr?.gloss_sequence ?? []
              const unsupported = tr?.unsupported_tokens ?? []
              const hasPlayable = Boolean(tr?.sign_units?.some((u) => u.label && u.recording_id))

              return (
                <div key={msg.id} className="space-y-2.5">
                  {/* Original User Input */}
                  <div className="flex justify-end">
                    <div className="max-w-[85%] rounded-[22px] rounded-br-md bg-primary px-4 py-2.5 text-sm text-white shadow-sm">
                      {isAudio && (
                        <div className="mb-1 flex items-center gap-1.5 text-[11px] font-medium text-white/85">
                          <FileAudio className="h-3.5 w-3.5" />
                          <span>{msg.audio_file_name}</span>
                          {msg.transcription?.provider && msg.transcription.provider !== "typed_text" && (
                            <span>· {msg.transcription.provider}</span>
                          )}
                        </div>
                      )}
                      <p className="whitespace-pre-wrap leading-6">{userText}</p>
                    </div>
                  </div>

                  {/* SYNC Translation Response */}
                  {tr && (
                    <div className="flex justify-start">
                      <div className="w-full max-w-[94%] space-y-2.5 rounded-[22px] rounded-bl-md bg-background p-3.5 text-xs ring-1 ring-black/5">
                        {/* Context & Meaning */}
                        {settings.showContextDetails && interp && (
                          <div className="space-y-1.5">
                            <div className="flex flex-wrap items-center gap-1.5">
                              <span className="font-bold text-foreground">Interpretation</span>
                              <span className="rounded-full bg-white px-2 py-0.5 text-[10px] font-semibold capitalize text-muted-foreground ring-1 ring-black/5">
                                {interp.speaker_intent}
                              </span>
                              {interp.negation && (
                                <span className="rounded-full bg-amber-50 px-2 py-0.5 text-[10px] font-semibold text-amber-700 ring-1 ring-amber-200">
                                  negation
                                </span>
                              )}
                              {contextApplied && (
                                <span className="rounded-full bg-secondary px-2 py-0.5 text-[10px] font-semibold text-primary">
                                  Context applied
                                </span>
                              )}
                            </div>
                            <p className="leading-5 text-foreground/90">
                              {ctxRes?.resolved_meaning && contextApplied
                                ? ctxRes.resolved_meaning
                                : interp.meaning_summary}
                            </p>
                            {resolvedRefs.length > 0 && (
                              <div className="flex flex-wrap gap-1.5 pt-0.5">
                                {resolvedRefs.map((ref, idx) => (
                                  <span
                                    key={idx}
                                    className="rounded-lg bg-secondary/80 px-2 py-0.5 text-[10px] font-medium text-primary"
                                  >
                                    {ref}
                                  </span>
                                ))}
                              </div>
                            )}
                            {ambiguities.length > 0 && (
                              <div className="flex items-start gap-1.5 rounded-xl bg-amber-50 px-2.5 py-2 text-[11px] leading-4 text-amber-800 ring-1 ring-amber-200/80">
                                <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-amber-600" />
                                <span>{ambiguities.join(" ")}</span>
                              </div>
                            )}
                          </div>
                        )}

                        {/* Gloss sequence */}
                        <div className={settings.showContextDetails && interp ? "border-t border-black/5 pt-2.5" : ""}>
                          <div className="flex flex-wrap items-center justify-between gap-2">
                            <span className="font-bold text-foreground">NSL Gloss Output</span>
                            <span
                              className={`rounded-full px-2 py-0.5 text-[10px] font-semibold capitalize ${
                                tr.status === "matched"
                                  ? "bg-emerald-50 text-emerald-700 ring-1 ring-emerald-200"
                                  : tr.status === "partial"
                                    ? "bg-amber-50 text-amber-700 ring-1 ring-amber-200"
                                    : "bg-slate-100 text-slate-600 ring-1 ring-slate-200"
                              }`}
                            >
                              {tr.status}
                            </span>
                          </div>

                          {glossSeq.length > 0 ? (
                            <div className="mt-2 flex flex-wrap gap-1.5">
                              {glossSeq.map((gloss, i) => (
                                <span
                                  key={`${gloss}-${i}`}
                                  className="rounded-xl bg-primary/10 px-2.5 py-1 text-[11px] font-bold tracking-wide text-primary"
                                >
                                  {gloss}
                                </span>
                              ))}
                            </div>
                          ) : (
                            <p className="mt-1.5 text-[11px] text-muted-foreground">
                              No verified recorded NSL sign matched this input.
                            </p>
                          )}

                          {unsupported.length > 0 && (
                            <div className="mt-2">
                              <span className="text-[10px] font-semibold text-red-700">
                                Unsupported (not fabricated):
                              </span>
                              <div className="mt-1 flex flex-wrap gap-1">
                                {unsupported.map((tok, i) => (
                                  <span
                                    key={`${tok}-${i}`}
                                    className="rounded-lg bg-red-50 px-2 py-0.5 text-[10px] font-medium text-red-700 ring-1 ring-red-200/70"
                                  >
                                    {tok.toUpperCase()}
                                  </span>
                                ))}
                              </div>
                            </div>
                          )}

                          {tr.translation_note && (
                            <p className="mt-2 text-[10px] leading-4 text-muted-foreground">
                              {tr.translation_note}
                            </p>
                          )}
                        </div>

                        {/* Play animation trigger */}
                        {hasPlayable && (
                          <div className="border-t border-black/5 pt-2.5">
                            <button
                              disabled={animLoadingId === msg.id}
                              onClick={() => void loadAnimationSequence(tr, msg.id, true)}
                              className="inline-flex items-center gap-1.5 rounded-full bg-primary px-3 py-1.5 text-[11px] font-semibold text-white shadow-sm transition hover:bg-primary/90 disabled:opacity-60"
                            >
                              {animLoadingId === msg.id ? (
                                <Loader2 className="h-3.5 w-3.5 animate-spin" />
                              ) : (
                                <Play className="h-3.5 w-3.5" />
                              )}
                              <span>
                                Play {tr.sign_units.length > 1 ? `${tr.sign_units.length} signs` : "sign animation"}
                              </span>
                            </button>
                          </div>
                        )}
                      </div>
                    </div>
                  )}
                </div>
              )
            })
          )}

          {sending && (
            <div className="flex justify-start">
              <div className="inline-flex items-center gap-2 rounded-2xl bg-background px-3.5 py-2 text-xs text-muted-foreground ring-1 ring-black/5">
                <Loader2 className="h-3.5 w-3.5 animate-spin text-primary" />
                Analyzing context & translating...
              </div>
            </div>
          )}
        </div>

        {/* Docked Sign Animation Viewer */}
        {activeAnim && settings.showSignOutput && (
          <section className="mt-2.5 shrink-0 rounded-[24px] bg-white p-3 shadow-sm ring-1 ring-black/5">
            <div className="flex items-center justify-between gap-2">
              <div className="min-w-0">
                <p className="truncate text-xs font-bold text-foreground">
                  {currentUnit ? currentUnit.phrase : activeAnim.label.replace(/_/g, " ")}
                  {sequence.length > 1 ? ` (${sequenceIndex + 1}/${sequence.length})` : ""}
                </p>
                <p className="text-[10px] text-muted-foreground">
                  Recorded landmarks · {(activeAnim.duration_ms / 1000).toFixed(1)}s ·{" "}
                  {activeAnim.recording_info.linguistic_validation_status.replace(/_/g, " ")}
                </p>
              </div>
              <button
                onClick={closeAnimation}
                className="inline-flex h-7 w-7 shrink-0 items-center justify-center rounded-full bg-background text-muted-foreground hover:text-foreground"
                aria-label="Close animation viewer"
              >
                <X className="h-4 w-4" />
              </button>
            </div>

            <div className="mt-2 h-40 overflow-hidden rounded-2xl ring-1 ring-black/10 md:h-48">
              <LandmarkViewer animation={activeAnim} frameIndex={playback.frameIndex} />
            </div>

            <div className="mt-2 flex items-center gap-2">
              <button
                onClick={playback.playing ? playback.pause : playback.play}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-primary text-white"
                aria-label={playback.playing ? "Pause" : "Play"}
              >
                {playback.playing ? <Pause className="h-3.5 w-3.5" /> : <Play className="h-3.5 w-3.5" />}
              </button>
              <button
                onClick={() => {
                  if (sequence.length > 0) {
                    sequenceIndexRef.current = 0
                    setSequenceIndex(0)
                    autoPlayRef.current = true
                    setActiveAnim(sequence[0].animation)
                  } else {
                    playback.replay()
                  }
                }}
                className="inline-flex h-8 w-8 shrink-0 items-center justify-center rounded-full bg-background text-foreground ring-1 ring-black/5"
                aria-label="Replay"
              >
                <RotateCcw className="h-3.5 w-3.5" />
              </button>
              <input
                type="range"
                min={0}
                max={Math.max(0, activeAnim.frame_count - 1)}
                value={playback.frameIndex}
                onChange={(e) => playback.seekIndex(Number(e.target.value))}
                className="min-w-0 flex-1 accent-[var(--primary)]"
                aria-label="Animation progress"
              />
              <select
                value={playback.speed}
                onChange={(e) => playback.setSpeed(Number(e.target.value))}
                className="rounded-lg bg-background px-1.5 py-1 text-[11px] font-semibold text-foreground ring-1 ring-black/5"
                aria-label="Playback speed"
              >
                {[0.5, 0.75, 1, 1.25, 1.5].map((s) => (
                  <option key={s} value={s}>
                    {s}x
                  </option>
                ))}
              </select>
            </div>

            {sequence.length > 1 && (
              <div className="mt-2 flex flex-wrap gap-1">
                {sequence.map((item, i) => (
                  <button
                    key={`${item.unit.recording_id}-${i}`}
                    onClick={() => {
                      sequenceIndexRef.current = i
                      setSequenceIndex(i)
                      autoPlayRef.current = true
                      setActiveAnim(item.animation)
                    }}
                    className={`rounded-full px-2 py-0.5 text-[10px] font-semibold ${
                      i === sequenceIndex
                        ? "bg-primary text-white"
                        : "bg-background text-foreground ring-1 ring-black/5"
                    }`}
                  >
                    {i + 1}. {item.unit.phrase}
                  </button>
                ))}
              </div>
            )}
          </section>
        )}

        {/* Pending voice note preview (when autoTranscribe is off) */}
        {pendingAudio && (
          <div className="mt-2.5 shrink-0 rounded-2xl bg-white p-3 shadow-sm ring-1 ring-black/5">
            <div className="flex items-center justify-between text-xs">
              <span className="font-semibold text-foreground">Voice note ready</span>
              <span className="text-muted-foreground">{fmtTime(pendingAudio.durationSec)}</span>
            </div>
            <audio controls src={pendingAudio.url} className="mt-2 w-full" preload="metadata" />
            <div className="mt-2 flex gap-2">
              <Button
                onClick={() => void sendPending()}
                disabled={sending}
                className="h-9 rounded-xl bg-primary text-xs text-white hover:bg-primary/90"
              >
                <SendHorizonal className="mr-1.5 h-3.5 w-3.5" />
                Translate
              </Button>
              <Button variant="outline" onClick={discardPending} className="h-9 rounded-xl text-xs">
                <Trash2 className="mr-1.5 h-3.5 w-3.5" />
                Discard
              </Button>
            </div>
          </div>
        )}

        {error && (
          <div className="mt-2.5 flex shrink-0 items-center justify-between gap-2 rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-700 ring-1 ring-red-200">
            <span className="min-w-0 leading-4">{error}</span>
            <button onClick={() => setError(null)} aria-label="Dismiss error" className="shrink-0">
              <X className="h-3.5 w-3.5" />
            </button>
          </div>
        )}

        {/* Composer */}
        <div className="mt-2.5 shrink-0 rounded-[24px] bg-white p-2.5 shadow-sm ring-1 ring-black/5">
          {recording && (
            <div className="mb-2 rounded-xl bg-red-50 px-3 py-2">
              <div className="flex items-center justify-between text-xs text-red-700">
                <span className="flex items-center gap-2 font-semibold">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
                  Recording {fmtTime(recordSeconds)}
                </span>
                <button
                  onClick={stopRecording}
                  className="inline-flex items-center gap-1 rounded-full bg-red-500 px-3 py-1 font-semibold text-white"
                >
                  <Square className="h-3 w-3" />
                  Stop
                </button>
              </div>
              <div className="mt-2 flex h-7 items-end justify-center gap-[3px]" aria-label="Recording level">
                {waveBars.map((h, i) => (
                  <span
                    key={i}
                    className="w-1 rounded-full bg-red-400 transition-[height] duration-75"
                    style={{ height: `${h}px` }}
                  />
                ))}
              </div>
            </div>
          )}

          <div className="flex items-end gap-2">
            <div className="relative">
              <button
                onClick={() => setShowPlus((s) => !s)}
                className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-background text-foreground ring-1 ring-black/5"
                aria-label="Upload audio"
                disabled={sending}
              >
                <Plus className="h-5 w-5" />
              </button>
              {showPlus && (
                <div className="absolute bottom-12 left-0 z-20 w-48 rounded-2xl bg-white p-2 shadow-lg ring-1 ring-black/10">
                  <button
                    onClick={() => fileInputRef.current?.click()}
                    className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm text-foreground hover:bg-background"
                  >
                    <Upload className="h-4 w-4 text-primary" />
                    Upload voice note
                  </button>
                  <p className="px-3 pb-1 text-[10px] text-muted-foreground">
                    WAV, MP3, M4A, WebM, OGG, AAC
                  </p>
                </div>
              )}
              <input
                ref={fileInputRef}
                type="file"
                accept="audio/*,.wav,.mp3,.m4a,.webm,.ogg,.aac"
                className="hidden"
                onChange={onPickFile}
              />
            </div>

            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              onKeyDown={(e) => {
                if (e.key === "Enter" && !e.shiftKey) {
                  e.preventDefault()
                  void handleSendText()
                }
              }}
              placeholder="Type English to translate to NSL..."
              rows={1}
              className="max-h-28 min-h-[40px] flex-1 resize-none rounded-2xl bg-background px-3.5 py-2.5 text-sm text-foreground outline-none ring-1 ring-black/5 placeholder:text-muted-foreground"
            />

            {text.trim() ? (
              <button
                onClick={() => void handleSendText()}
                disabled={sending}
                className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-primary text-white shadow-sm disabled:opacity-50"
                aria-label="Send message"
              >
                <SendHorizonal className="h-4 w-4" />
              </button>
            ) : (
              <button
                onClick={recording ? stopRecording : () => void startRecording()}
                disabled={sending}
                className={`inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full text-white shadow-sm disabled:opacity-50 ${
                  recording ? "bg-red-500" : "bg-primary"
                }`}
                aria-label={recording ? "Stop recording" : "Record voice note"}
              >
                {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
            )}
          </div>
        </div>
      </div>
    </AppShell>
  )
}
