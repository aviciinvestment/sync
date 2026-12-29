import { useEffect, useRef, useState } from "react"
import { Mic, Plus, SendHorizonal, Square, X, FileAudio, Upload, Loader2, Languages, Trash2, Settings } from "lucide-react"
import { useNavigate } from "react-router-dom"
import { Button } from "@/components/ui/button"
import { LandmarkViewer } from "@/components/landmark/LandmarkViewer"
import { useAnimationPlayback } from "@/hooks/useAnimationPlayback"
import { fetchAnimation, translateSpeechText, translateVoiceNote } from "@/lib/api"
import type { AnimationResponse, SpeechTranslationResponse } from "@/types/animation"



type Role = "user" | "system"
type MsgKind = "text" | "audio"
interface ChatMsg {
  id: string
  role: Role
  kind: MsgKind
  text?: string
  audioUrl?: string
  fileName?: string
  mimeType?: string
  durationSec?: number
  transcript?: string
  translation?: SpeechTranslationResponse | null
  anim?: AnimationResponse | null
  status?: string
  error?: string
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
function fmt(sec: number): string {
  const m = Math.floor(sec / 60); const s = sec % 60
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
}
function uid() { return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}` }

type AppSettings = { displayName: string; preferredSignLanguage: string; playbackSpeed: number; autoTranscribe: boolean; showSignOutput: boolean }
const SETTINGS_KEY = "sync.settings.v1"
const DEFAULT_SETTINGS: AppSettings = { displayName: "SYNC User", preferredSignLanguage: "Nigerian Sign Language", playbackSpeed: 1, autoTranscribe: false, showSignOutput: true }
function loadSettings(): AppSettings {
  try { const raw = localStorage.getItem(SETTINGS_KEY); return raw ? { ...DEFAULT_SETTINGS, ...JSON.parse(raw) } : DEFAULT_SETTINGS } catch { return DEFAULT_SETTINGS }
}

export function Home() {
  const navigate = useNavigate()
  const [settings] = useState<AppSettings>(loadSettings)
  const [text, setText] = useState("")
  const [messages, setMessages] = useState<ChatMsg[]>([
    { id: uid(), role: "system", kind: "text", text: "Hi. Type a message, record a voice note, or upload audio. Use the mini translate icon under any message to transcribe/translate it." }
  ])
  const [recording, setRecording] = useState(false)
  const [recordSeconds, setRecordSeconds] = useState(0)
  const [pendingAudio, setPendingAudio] = useState<{ blob: Blob; url: string; mime: string; durationSec: number } | null>(null)
  const [showPlus, setShowPlus] = useState(false)
  const [busyId, setBusyId] = useState<string | null>(null)
  const [micError, setMicError] = useState<string | null>(null)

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
  const [waveBars, setWaveBars] = useState<number[]>(Array(28).fill(6))

  const [activeAnim, setActiveAnim] = useState<AnimationResponse | null>(null)
  const playback = useAnimationPlayback(activeAnim)

  useEffect(() => { playback.setSpeed(settings.playbackSpeed) }, [settings.playbackSpeed, playback.setSpeed])

  useEffect(() => { listRef.current?.scrollTo({ top: listRef.current.scrollHeight, behavior: "smooth" }) }, [messages, pendingAudio])

  useEffect(() => {
    return () => { if (timerRef.current) window.clearInterval(timerRef.current); streamRef.current?.getTracks().forEach(t => t.stop()) }
  }, [])

  useEffect(() => () => { if (pendingAudio?.url) URL.revokeObjectURL(pendingAudio.url) }, [pendingAudio])

  const stopMeter = () => {
    if (rafRef.current) { cancelAnimationFrame(rafRef.current); rafRef.current = null }
    if (audioCtxRef.current) { audioCtxRef.current.close().catch(() => {}); audioCtxRef.current = null }
    analyserRef.current = null
    setWaveBars(Array(28).fill(6))
  }

  const startMeter = (stream: MediaStream) => {
    try {
      const Ctx = (window.AudioContext || (window as any).webkitAudioContext)
      if (!Ctx) return
      const ctx = new Ctx()
      const source = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 256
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
        const step = Math.floor(data.length / 28)
        for (let i = 0; i < 28; i++) {
          let sum = 0
          for (let j = 0; j < step; j++) sum += data[i * step + j] || 0
          const avg = sum / Math.max(1, step)
          bars.push(Math.max(6, Math.min(40, (avg / 255) * 40)))
        }
        setWaveBars(bars)
        rafRef.current = requestAnimationFrame(tick)
      }
      rafRef.current = requestAnimationFrame(tick)
    } catch {
      // meter is visual only; recording still works
    }
  }

  const cleanup = () => { if (timerRef.current) { window.clearInterval(timerRef.current); timerRef.current = null } stopMeter(); streamRef.current?.getTracks().forEach(t => t.stop()); streamRef.current = null }

  const startRecording = async () => {
    setMicError(null)
    if (!window.isSecureContext) { setMicError("Microphone needs localhost or HTTPS."); return }
    if (!navigator.mediaDevices?.getUserMedia) { setMicError("Microphone not supported in this browser."); return }
    if (typeof MediaRecorder === "undefined") { setMicError("MediaRecorder not supported. Use file upload."); return }
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true } })
      streamRef.current = stream
      startMeter(stream)
      // permission granted by browser prompt
      const mime = pickMimeType()
      const rec = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      chunksRef.current = []
      rec.ondataavailable = (e) => { if (e.data?.size > 0) chunksRef.current.push(e.data) }
      rec.onerror = () => { setMicError("Recording failed. Try again."); setRecording(false); cleanup() }
      rec.onstop = () => {
        cleanup()
        const actualMime = rec.mimeType || mime || "audio/webm"
        const blob = new Blob(chunksRef.current, { type: actualMime })
        if (!blob.size) { setMicError("No audio captured."); return }
        const url = URL.createObjectURL(blob)
        const durationSec = Math.max(1, Math.round((Date.now() - startedRef.current) / 1000))
        setPendingAudio(prev => { if (prev?.url) URL.revokeObjectURL(prev.url); return { blob, url, mime: actualMime, durationSec } })
      }
      recorderRef.current = rec
      rec.start(250)
      startedRef.current = Date.now()
      setRecordSeconds(0)
      setRecording(true)
      timerRef.current = window.setInterval(() => setRecordSeconds(Math.floor((Date.now() - startedRef.current) / 1000)), 250)
    } catch (e: any) {
      cleanup()
      if (e?.name === "NotAllowedError" || e?.name === "PermissionDeniedError") { setMicError("Microphone permission denied. Allow mic access and retry.") }
      else if (e?.name === "NotFoundError") setMicError("No microphone found.")
      else setMicError(e?.message || "Could not access microphone.")
    }
  }

  const stopRecording = () => {
    const r = recorderRef.current
    if (r && r.state !== "inactive") try { r.stop() } catch { cleanup() }
    recorderRef.current = null
    setRecording(false)
  }

  const discardPending = () => { setPendingAudio(p => { if (p?.url) URL.revokeObjectURL(p.url); return null }); setRecordSeconds(0) }

  const sendPendingAudio = () => {
    if (!pendingAudio) return
    const ext = extForMime(pendingAudio.mime)
    const msg: ChatMsg = { id: uid(), role: "user", kind: "audio", audioUrl: pendingAudio.url, fileName: `voice-note.${ext}`, mimeType: pendingAudio.mime, durationSec: pendingAudio.durationSec }
    setMessages(m => [...m, msg])
    setPendingAudio(null)
    setRecordSeconds(0)
    if (settings.autoTranscribe) void transcribeMsg(msg)
  }

  const sendText = () => {
    const t = text.trim(); if (!t) return
    setMessages(m => [...m, { id: uid(), role: "user", kind: "text", text: t }])
    setText("")
  }

  const onPickFile = (e: React.ChangeEvent<HTMLInputElement>) => {
    const f = e.target.files?.[0]; e.target.value = ""
    if (!f) return
    const url = URL.createObjectURL(f)
    setMessages(m => [...m, { id: uid(), role: "user", kind: "audio", audioUrl: url, fileName: f.name, mimeType: f.type || "audio/wav" }])
    setShowPlus(false)
  }

  const resolveAnim = async (r: SpeechTranslationResponse): Promise<AnimationResponse | null> => {
    const unit = r.translation.sign_units.find(u => u.label && u.recording_id)
    if (!unit?.label) return null
    return fetchAnimation(unit.label, unit.recording_id ?? undefined)
  }

  const transcribeMsg = async (msg: ChatMsg) => {
    setBusyId(msg.id); setMicError(null)
    setMessages(m => m.map(x => x.id === msg.id ? { ...x, error: undefined, status: "Transcribing..." } : x))
    try {
      let res: SpeechTranslationResponse
      if (msg.kind === "audio") {
        const blob = await (await fetch(msg.audioUrl!)).blob()
        const file = new File([blob], msg.fileName || "audio.webm", { type: msg.mimeType || blob.type || "audio/webm" })
        res = await translateVoiceNote(file)
      } else {
        res = await translateSpeechText(msg.text || "")
      }
      let anim: AnimationResponse | null = null
      try { anim = await resolveAnim(res) } catch { /* no anim */ }
      if (anim && settings.showSignOutput) { setActiveAnim(anim); playback.replay() }
      setMessages(m => m.map(x => x.id === msg.id ? { ...x, transcript: res.transcription.text, translation: res, anim, status: undefined } : x))
    } catch (e: any) {
      setMessages(m => m.map(x => x.id === msg.id ? { ...x, status: undefined, error: e?.message || "Transcription failed." } : x))
    } finally { setBusyId(null) }
  }

  return (
    <div className="min-h-dvh bg-background">
      <div className="mx-auto flex min-h-dvh w-full max-w-md flex-col px-4 pt-6 pb-4">
        <header className="flex items-center justify-between gap-3">
          <div className="flex min-w-0 items-center gap-3">
            <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-primary text-sm font-extrabold text-white">S</span>
            <div className="min-w-0">
              <p className="text-lg font-extrabold leading-none tracking-tight text-foreground">SYNC</p>
              <p className="mt-1 text-[11px] leading-none text-muted-foreground">Nigerian Sign Language chat</p>
            </div>
          </div>
          <button onClick={() => navigate("/settings")} className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-full bg-white text-foreground shadow-sm ring-1 ring-black/5" aria-label="Settings">
            <Settings className="h-5 w-5" />
          </button>
        </header>

        <div ref={listRef} className="mt-4 flex-1 space-y-3 overflow-y-auto rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5" style={{ minHeight: "45vh", maxHeight: "52vh" }}>
          {messages.map((msg) => (
            <div key={msg.id} className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}>
              <div className={`max-w-[85%] rounded-[20px] px-3 py-2.5 text-sm shadow-sm ring-1 ring-black/5 ${msg.role === "user" ? "bg-primary text-white" : "bg-secondary text-foreground"}`}>
                {msg.kind === "text" && <p className="whitespace-pre-wrap leading-6">{msg.text}</p>}
                {msg.kind === "audio" && (
                  <div>
                    <div className="mb-1 flex items-center gap-2 text-xs opacity-90"><FileAudio className="h-4 w-4" /> <span>{msg.fileName || "Voice note"}{msg.durationSec ? ` · ${fmt(msg.durationSec)}` : ""}</span></div>
                    <audio controls src={msg.audioUrl} className="w-full max-w-[220px]" preload="metadata" />
                  </div>
                )}
                {msg.status && <p className="mt-2 text-[11px] opacity-80">{msg.status}</p>}
                {msg.error && <p className="mt-2 text-[11px] text-red-200">{msg.error}</p>}
                {msg.transcript && (
                  <div className={`mt-2 rounded-xl px-2.5 py-2 text-xs ${msg.role === "user" ? "bg-white/15 text-white" : "bg-white text-foreground"}`}>
                    <p className="font-semibold">Transcript</p>
                    <p className="mt-1 leading-5">{msg.transcript}</p>
                    {msg.translation && <p className="mt-1 opacity-80">{msg.translation.translation.message}</p>}
                  </div>
                )}
                <div className="mt-2 flex items-center gap-2">
                  <button disabled={busyId === msg.id} onClick={() => void transcribeMsg(msg)}
                    className={`inline-flex items-center gap-1 rounded-full px-2 py-1 text-[10px] font-semibold ${msg.role === "user" ? "bg-white/15 hover:bg-white/25" : "bg-white hover:bg-slate-50"} disabled:opacity-50`}
                    aria-label="Transcribe / translate">
                    {busyId === msg.id ? <Loader2 className="h-3 w-3 animate-spin" /> : <Languages className="h-3 w-3" />}
                    Transcribe
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>

        {pendingAudio && (
          <div className="mt-3 rounded-2xl bg-white p-3 shadow-sm ring-1 ring-black/5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-semibold text-foreground">Voice note ready — send?</p>
              <span className="text-xs text-muted-foreground">{fmt(pendingAudio.durationSec)}</span>
            </div>
            <audio controls src={pendingAudio.url} className="mt-2 w-full" preload="metadata" />
            <div className="mt-2 flex gap-2">
              <Button onClick={sendPendingAudio} className="rounded-xl bg-primary text-white hover:bg-primary/90"><SendHorizonal className="mr-2 h-4 w-4" />Send</Button>
              <Button variant="outline" onClick={discardPending} className="rounded-xl"><Trash2 className="mr-2 h-4 w-4" />Discard</Button>
            </div>
          </div>
        )}

        {micError && <div className="mt-3 rounded-2xl bg-red-50 px-3 py-2 text-xs text-red-700 ring-1 ring-red-200">{micError}</div>}

        {activeAnim && (
          <div className="mt-3 rounded-2xl bg-white p-3 shadow-sm ring-1 ring-black/5">
            <div className="flex items-center justify-between">
              <p className="text-xs font-bold text-foreground">Sign output: {activeAnim.label.replace(/_/g, " ")}</p>
              <button onClick={() => setActiveAnim(null)} className="text-muted-foreground"><X className="h-4 w-4" /></button>
            </div>
            <div className="mt-2 aspect-[4/3] overflow-hidden rounded-xl ring-1 ring-black/10">
              <LandmarkViewer animation={activeAnim} frameIndex={playback.frameIndex} />
            </div>
            <div className="mt-2 flex gap-2">
              <Button onClick={playback.playing ? playback.pause : playback.play} className="rounded-xl bg-primary text-white hover:bg-primary/90">{playback.playing ? "Pause" : "Play"}</Button>
              <Button variant="outline" onClick={playback.replay} className="rounded-xl">Replay</Button>
            </div>
          </div>
        )}

        <div className="mt-3 rounded-[24px] bg-white p-3 shadow-sm ring-1 ring-black/5">
          {recording && (
            <div className="mb-2 rounded-xl bg-red-50 px-3 py-2">
              <div className="flex items-center justify-between text-xs text-red-700">
                <span className="flex items-center gap-2 font-semibold">
                  <span className="h-2 w-2 animate-pulse rounded-full bg-red-500" />
                  Recording {fmt(recordSeconds)}
                </span>
                <button onClick={stopRecording} className="inline-flex items-center gap-1 rounded-full bg-red-500 px-3 py-1 font-semibold text-white"><Square className="h-3 w-3" />Stop</button>
              </div>
              <div className="mt-2 flex h-10 items-end gap-[2px]" aria-label="Recording level">
                {waveBars.map((h, i) => (
                  <span key={i} className="w-1 rounded-full bg-red-400 transition-[height] duration-75" style={{ height: `${h}px` }} />
                ))}
              </div>
            </div>
          )}
          <div className="flex items-end gap-2">
            <div className="relative">
              <button onClick={() => setShowPlus(s => !s)} className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-background text-foreground ring-1 ring-black/5" aria-label="Add">
                <Plus className="h-5 w-5" />
              </button>
              {showPlus && (
                <div className="absolute bottom-12 left-0 w-44 rounded-2xl bg-white p-2 shadow-lg ring-1 ring-black/10">
                  <button onClick={() => fileInputRef.current?.click()} className="flex w-full items-center gap-2 rounded-xl px-3 py-2 text-sm hover:bg-background">
                    <Upload className="h-4 w-4 text-primary" /> Upload audio
                  </button>
                  <p className="px-3 pb-1 text-[10px] text-muted-foreground">WAV, MP3, M4A, WebM, OGG</p>
                </div>
              )}
              <input ref={fileInputRef} type="file" accept="audio/*,.wav,.mp3,.m4a,.webm,.ogg,.aac" className="hidden" onChange={onPickFile} />
            </div>

            <textarea
              value={text}
              onChange={(e) => setText(e.target.value)}
              placeholder="Type a message..."
              rows={1}
              className="max-h-28 min-h-[40px] flex-1 resize-none rounded-2xl bg-background px-3 py-2 text-sm outline-none ring-1 ring-black/5"
            />

            {text.trim() ? (
              <button onClick={sendText} className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-primary text-white" aria-label="Send">
                <SendHorizonal className="h-4 w-4" />
              </button>
            ) : (
              <button onClick={recording ? stopRecording : () => void startRecording()}
                className={`inline-flex h-10 w-10 items-center justify-center rounded-full ${recording ? "bg-red-500 text-white" : "bg-primary text-white"}`}
                aria-label={recording ? "Stop recording" : "Record voice note"}>
                {recording ? <Square className="h-4 w-4" /> : <Mic className="h-4 w-4" />}
              </button>
            )}
          </div>
          <p className="mt-2 text-[10px] text-muted-foreground">Mic records locally; you choose Send or Discard. Transcribe uses backend Groq ASR when configured.</p>
        </div>
      </div>
    </div>
  )
}




