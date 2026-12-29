import { useEffect, useRef, useState } from "react"
import { Mic, Square, Upload, Loader2, AlertCircle, RotateCcw, PlayCircle } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"
import { Button } from "@/components/ui/button"
import { LandmarkViewer } from "@/components/landmark/LandmarkViewer"
import { useAnimationPlayback } from "@/hooks/useAnimationPlayback"
import { fetchAnimation, transcribeAudio, translateSpeechText, translateVoiceNote } from "@/lib/api"
import type { AnimationResponse, SpeechTranslationResponse } from "@/types/animation"

type Mode = "upload" | "record"
type MicPermission = "unknown" | "granted" | "denied" | "prompt" | "unsupported"

function pickMimeType(): string {
  if (typeof MediaRecorder === "undefined") return ""
  const candidates = [
    "audio/webm;codecs=opus",
    "audio/webm",
    "audio/ogg;codecs=opus",
    "audio/mp4",
  ]
  for (const c of candidates) {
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

function formatDuration(sec: number): string {
  const m = Math.floor(sec / 60)
  const s = sec % 60
  return `${String(m).padStart(2, "0")}:${String(s).padStart(2, "0")}`
}

export function Conversation() {
  const [mode, setMode] = useState<Mode>("upload")
  const [file, setFile] = useState<File | null>(null)
  const [typed, setTyped] = useState("")
  const [recording, setRecording] = useState(false)
  const [status, setStatus] = useState<string>("Idle")
  const [error, setError] = useState<string | null>(null)
  const [result, setResult] = useState<SpeechTranslationResponse | null>(null)
  const [animation, setAnimation] = useState<AnimationResponse | null>(null)
  const [busy, setBusy] = useState(false)

  const [micPermission, setMicPermission] = useState<MicPermission>("unknown")
  const [recordSeconds, setRecordSeconds] = useState(0)
  const [audioUrl, setAudioUrl] = useState<string | null>(null)

  const mediaRecorderRef = useRef<MediaRecorder | null>(null)
  const chunksRef = useRef<Blob[]>([])
  const streamRef = useRef<MediaStream | null>(null)
  const timerRef = useRef<number | null>(null)
  const startedAtRef = useRef<number>(0)

  const playback = useAnimationPlayback(animation)

  const clearTimer = () => {
    if (timerRef.current !== null) {
      window.clearInterval(timerRef.current)
      timerRef.current = null
    }
  }

  const cleanupStream = () => {
    streamRef.current?.getTracks().forEach((t) => t.stop())
    streamRef.current = null
  }

  const revokeAudioUrl = () => {
    setAudioUrl((prev) => {
      if (prev) URL.revokeObjectURL(prev)
      return null
    })
  }

  useEffect(() => {
    let cancelled = false
    async function checkPermission() {
      if (!window.isSecureContext) {
        if (!cancelled) setMicPermission("unsupported")
        return
      }
      if (!navigator.mediaDevices?.getUserMedia) {
        if (!cancelled) setMicPermission("unsupported")
        return
      }
      try {
        const perms = (navigator as Navigator & { permissions?: Permissions }).permissions
        if (!perms?.query) {
          if (!cancelled) setMicPermission("prompt")
          return
        }
        const status = await perms.query({ name: "microphone" as PermissionName })
        if (cancelled) return
        setMicPermission(status.state as MicPermission)
        status.onchange = () => setMicPermission(status.state as MicPermission)
      } catch {
        if (!cancelled) setMicPermission("prompt")
      }
    }
    void checkPermission()
    return () => {
      cancelled = true
      clearTimer()
      cleanupStream()
    }
  }, [])

  useEffect(() => {
    return () => {
      if (audioUrl) URL.revokeObjectURL(audioUrl)
    }
  }, [audioUrl])

  const loadAnimationForResult = async (r: SpeechTranslationResponse) => {
    const unit = r.translation.sign_units.find((u) => u.label && u.recording_id)
    if (!unit?.label) {
      setAnimation(null)
      return
    }
    const anim = await fetchAnimation(unit.label, unit.recording_id ?? undefined)
    setAnimation(anim)
    playback.replay()
  }

  const runText = async () => {
    const text = typed.trim()
    if (!text) return
    setBusy(true); setError(null); setResult(null); setAnimation(null)
    try {
      setStatus("Understanding and translating text...")
      const r = await translateSpeechText(text)
      setResult(r)
      setStatus("Resolving sign animation...")
      await loadAnimationForResult(r)
      setStatus("Ready")
    } catch (e) {
      setError(e instanceof Error ? e.message : "Translation failed.")
      setStatus("Failed")
    } finally { setBusy(false) }
  }

  const runFile = async (f: File) => {
    setBusy(true); setError(null); setResult(null); setAnimation(null)
    try {
      setStatus("Uploading and transcribing audio...")
      const r = await translateVoiceNote(f)
      setResult(r)
      setStatus("Resolving sign animation...")
      await loadAnimationForResult(r)
      setStatus("Ready")
    } catch (e) {
      setError(e instanceof Error ? e.message : "Audio translation failed.")
      setStatus("Failed")
    } finally { setBusy(false) }
  }

  const runTranscribeOnly = async (f: File) => {
    setBusy(true); setError(null)
    try {
      setStatus("Transcribing audio...")
      const t = await transcribeAudio(f)
      setTyped(t.text)
      setStatus("Transcribed. You can now translate the text.")
    } catch (e) {
      setError(e instanceof Error ? e.message : "Transcription failed.")
      setStatus("Failed")
    } finally { setBusy(false) }
  }

  const startRecording = async () => {
    setError(null)
    setResult(null)
    setAnimation(null)

    if (!window.isSecureContext) {
      setMicPermission("unsupported")
      setError("Microphone requires a secure context. Use localhost or HTTPS.")
      return
    }
    if (!navigator.mediaDevices?.getUserMedia) {
      setMicPermission("unsupported")
      setError("Microphone recording is not supported in this browser.")
      return
    }
    if (typeof MediaRecorder === "undefined") {
      setError("MediaRecorder is not supported in this browser. Use audio upload instead.")
      return
    }

    try {
      const stream = await navigator.mediaDevices.getUserMedia({
        audio: { echoCancellation: true, noiseSuppression: true, autoGainControl: true },
      })
      streamRef.current = stream
      setMicPermission("granted")

      const mime = pickMimeType()
      const recorder = mime ? new MediaRecorder(stream, { mimeType: mime }) : new MediaRecorder(stream)
      chunksRef.current = []

      recorder.ondataavailable = (ev: BlobEvent) => {
        if (ev.data && ev.data.size > 0) chunksRef.current.push(ev.data)
      }
      recorder.onerror = () => {
        setError("Recording failed. Please try again or upload an audio file.")
        setStatus("Recording error")
        setRecording(false)
        clearTimer()
        cleanupStream()
      }
      recorder.onstop = () => {
        clearTimer()
        cleanupStream()
        const actualMime = recorder.mimeType || mime || "audio/webm"
        const blob = new Blob(chunksRef.current, { type: actualMime })
        if (blob.size === 0) {
          setError("No audio was captured. Check microphone permission and try again.")
          setStatus("No audio captured")
          return
        }
        const ext = extForMime(actualMime)
        const recorded = new File([blob], `voice-note.${ext}`, { type: actualMime })
        revokeAudioUrl()
        const url = URL.createObjectURL(blob)
        setAudioUrl(url)
        setFile(recorded)
        setStatus(`Voice note recorded (${formatDuration(Math.max(1, Math.round((Date.now() - startedAtRef.current) / 1000)))}). Play it back or submit for transcription.`)
      }

      mediaRecorderRef.current = recorder
      recorder.start(250) // timeslice improves dataavailable reliability across browsers
      startedAtRef.current = Date.now()
      setRecordSeconds(0)
      setRecording(true)
      setStatus("Recording... speak clearly, then tap Stop.")
      clearTimer()
      timerRef.current = window.setInterval(() => {
        setRecordSeconds(Math.floor((Date.now() - startedAtRef.current) / 1000))
      }, 250)
    } catch (e) {
      cleanupStream()
      const err = e as DOMException
      if (err?.name === "NotAllowedError" || err?.name === "PermissionDeniedError") {
        setMicPermission("denied")
        setError("Microphone permission was denied. Allow microphone access in browser settings and try again.")
      } else if (err?.name === "NotFoundError" || err?.name === "DevicesNotFoundError") {
        setError("No microphone was found. Connect a microphone or use audio upload.")
      } else if (err?.name === "NotReadableError") {
        setError("Microphone is in use by another app or unavailable.")
      } else {
        setError(err?.message || "Could not access microphone.")
      }
      setStatus("Microphone unavailable")
    }
  }

  const stopRecording = () => {
    const recorder = mediaRecorderRef.current
    if (!recorder || recorder.state === "inactive") return
    try {
      recorder.stop()
    } catch {
      cleanupStream()
      clearTimer()
      setRecording(false)
      setError("Could not stop recording cleanly. Please try again.")
    }
    mediaRecorderRef.current = null
    setRecording(false)
  }

  const retakeRecording = () => {
    if (recording) stopRecording()
    revokeAudioUrl()
    setFile(null)
    setRecordSeconds(0)
    setError(null)
    setStatus("Ready to record a new voice note.")
  }

  const t = result?.translation
  const tr = result?.transcription

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-6">
        <header>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">SYNC</p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">Speech to NSL</h1>
          <p className="mt-2 text-sm text-muted-foreground">Voice-note translation prototype. Live Android overlay/mic service is Milestone 6-7.</p>
        </header>

        <div className="mt-4 flex gap-2">
          {(["upload", "record"] as Mode[]).map((m) => (
            <button key={m} onClick={() => setMode(m)}
              className={`rounded-full px-4 py-2 text-xs font-semibold ${mode === m ? "bg-primary text-white" : "bg-white text-foreground ring-1 ring-black/5"}`}>
              {m === "upload" ? "Upload audio" : "Record voice note"}
            </button>
          ))}
        </div>

        <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
          {mode === "upload" ? (
            <label className="flex cursor-pointer flex-col items-center gap-2 rounded-2xl border border-dashed border-black/15 bg-background p-5 text-center">
              <Upload className="h-5 w-5 text-primary" />
              <span className="text-sm font-semibold text-foreground">{file ? file.name : "Choose an audio/voice-note file"}</span>
              <span className="text-xs text-muted-foreground">WAV, MP3, M4A, WebM, OGG. Max size set by server.</span>
              <input type="file" accept="audio/*,.wav,.mp3,.m4a,.webm,.ogg,.aac" className="hidden"
                onChange={(e) => { const f = e.target.files?.[0] ?? null; setFile(f); if (f) { revokeAudioUrl(); setAudioUrl(URL.createObjectURL(f)); setStatus(`Selected file: ${f.name}`); } }} />
            </label>
          ) : (
            <div className="flex flex-col items-center gap-3 rounded-2xl bg-background p-5">
              <div className="flex w-full items-center justify-between text-xs">
                <span className="font-semibold text-foreground">Microphone permission</span>
                <span className={`rounded-full px-2 py-1 font-medium ${micPermission === "granted" ? "bg-green-100 text-green-700" : micPermission === "denied" ? "bg-red-100 text-red-700" : micPermission === "unsupported" ? "bg-amber-100 text-amber-700" : "bg-slate-100 text-slate-700"}`}>
                  {micPermission}
                </span>
              </div>
              <button onClick={recording ? stopRecording : startRecording}
                className={`inline-flex h-14 w-14 items-center justify-center rounded-full ${recording ? "bg-red-500 text-white" : "bg-primary text-white"}`}
                aria-label={recording ? "Stop recording" : "Start recording"}>
                {recording ? <Square className="h-5 w-5" /> : <Mic className="h-5 w-5" />}
              </button>
              <p className="text-sm font-semibold text-foreground">{recording ? "Recording..." : "Tap to record a voice note"}</p>
              <p className="text-2xl font-mono tabular-nums text-foreground">{formatDuration(recordSeconds)}</p>
              <p className="text-xs text-muted-foreground text-center">Microphone access is explicit. Recording stays local until you submit. Use localhost/HTTPS.</p>
              <div className="flex gap-2">
                <Button type="button" variant="outline" className="rounded-xl" onClick={retakeRecording} disabled={busy && !recording}>
                  <RotateCcw className="mr-2 h-4 w-4" /> Retake
                </Button>
              </div>
            </div>
          )}

          {audioUrl && (
            <div className="mt-4 rounded-2xl bg-background p-3 ring-1 ring-black/5">
              <p className="mb-2 flex items-center gap-2 text-xs font-semibold text-foreground"><PlayCircle className="h-4 w-4 text-primary" /> Playback before submission</p>
              <audio controls src={audioUrl} className="w-full" preload="metadata" />
              {file && <p className="mt-2 text-xs text-muted-foreground">{file.name} ({Math.max(1, Math.round(file.size / 1024))} KB)</p>}
            </div>
          )}

          <div className="mt-4 flex flex-wrap gap-2">
            <Button disabled={!file || busy || recording} onClick={() => file && runFile(file)} className="rounded-2xl bg-primary text-white hover:bg-primary/90">
              {busy ? <Loader2 className="mr-2 h-4 w-4 animate-spin" /> : null}
              Transcribe + Translate
            </Button>
            <Button disabled={!file || busy || recording} variant="outline" onClick={() => file && runTranscribeOnly(file)} className="rounded-2xl">
              Transcribe only
            </Button>
          </div>
        </section>

        <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
          <p className="text-sm font-bold text-foreground">Transcript / typed text</p>
          <p className="mt-1 text-xs text-muted-foreground">You can edit transcript before translation. This is useful when ASR is unavailable.</p>
          <textarea value={typed} onChange={(e) => setTyped(e.target.value)}
            placeholder="Transcript will appear here, or type text to test the translation pipeline..."
            className="mt-3 min-h-[100px] w-full resize-none rounded-2xl bg-background p-3 text-sm outline-none ring-1 ring-black/5" />
          <Button disabled={!typed.trim() || busy} onClick={runText} className="mt-3 rounded-2xl bg-primary text-white hover:bg-primary/90">
            Translate text
          </Button>
        </section>

        <div className="mt-4 rounded-2xl bg-white px-4 py-3 text-xs text-muted-foreground ring-1 ring-black/5">
          <span className="font-semibold text-foreground">Status:</span> {status}
        </div>

        {error && (
          <div className="mt-4 flex gap-3 rounded-2xl bg-white p-4 ring-1 ring-red-200">
            <AlertCircle className="h-5 w-5 shrink-0 text-red-500" />
            <div className="text-sm text-foreground">{error}</div>
          </div>
        )}

        {tr && (
          <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <p className="text-sm font-bold text-foreground">Transcription</p>
            <p className="mt-2 text-sm text-foreground">{tr.text}</p>
            <p className="mt-2 text-xs text-muted-foreground">Provider: {tr.provider}{tr.model ? ` (${tr.model})` : ""} {tr.language ? `| lang: ${tr.language}` : ""}</p>
            {tr.warnings?.length ? <p className="mt-2 text-xs text-amber-700">{tr.warnings.join(" ")}</p> : null}
          </section>
        )}

        {result && (
          <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <p className="text-sm font-bold text-foreground">Context interpretation</p>
            <p className="mt-2 text-sm text-foreground">{result.interpretation.meaning_summary}</p>
            <div className="mt-2 space-y-1 text-xs text-muted-foreground">
              <p>Intent: {result.interpretation.speaker_intent} | source: {result.interpretation.source} | confidence: {result.interpretation.confidence.toFixed(2)}</p>
              <p>Question: {String(result.interpretation.question)} | Negation: {String(result.interpretation.negation)} | Command: {String(result.interpretation.command)}</p>
              {result.interpretation.idioms.length > 0 && <p>Idioms: {result.interpretation.idioms.join("; ")}</p>}
              {result.interpretation.ambiguities.length > 0 && <p className="text-amber-700">Ambiguities: {result.interpretation.ambiguities.join("; ")}</p>}
            </div>
          </section>
        )}

        {t && (
          <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <p className="text-sm font-bold text-foreground">NSL translation (recorded-sign resolution)</p>
            <p className="mt-2 text-sm text-foreground">{t.translated_text || "No verified sign sequence resolved."}</p>
            <p className="mt-2 text-xs text-muted-foreground">{t.message}</p>
            <p className="mt-2 text-xs text-amber-700">Only verified recorded signs are shown. Missing signs are not fabricated.</p>
          </section>
        )}

        {animation && (
          <section className="mt-4 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <p className="text-sm font-bold text-foreground">Sign animation</p>
            <div className="mt-3 aspect-[4/3] overflow-hidden rounded-2xl ring-1 ring-black/10">
              <LandmarkViewer animation={animation} frameIndex={playback.frameIndex} />
            </div>
            <div className="mt-3 flex items-center gap-2">
              <Button onClick={playback.playing ? playback.pause : playback.play} className="rounded-xl bg-primary text-white hover:bg-primary/90">
                {playback.playing ? "Pause" : "Play"}
              </Button>
              <Button onClick={playback.replay} variant="outline" className="rounded-xl">Replay</Button>
              <span className="text-xs text-muted-foreground">Frame {playback.frameIndex + 1}/{animation.frame_count}</span>
            </div>
          </section>
        )}
      </div>
      <BottomNav />
    </div>
  )
}
