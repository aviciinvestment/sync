import { useCallback, useEffect, useState } from "react"
import { useLocation } from "react-router-dom"
import { AlertCircle, ArrowLeft, Pause, Play, RotateCcw, Sparkles } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"
import { Button } from "@/components/ui/button"
import { LandmarkViewer } from "@/components/landmark/LandmarkViewer"
import { useAnimationPlayback } from "@/hooks/useAnimationPlayback"
import { fetchAnimation, fetchSigns, translateText } from "@/lib/api"
import type { AnimationResponse, SignSummary, TranslationResponse } from "@/types/animation"

interface LocationState {
  text?: string
}

const speeds = [0.5, 1, 1.5, 2]

export function SignTranslate() {
  const location = useLocation()
  const incoming = (location.state as LocationState | null)?.text ?? ""

  const [query, setQuery] = useState(incoming)
  const [signs, setSigns] = useState<SignSummary[]>([])
  const [translation, setTranslation] = useState<TranslationResponse | null>(null)
  const [animation, setAnimation] = useState<AnimationResponse | null>(null)
  const [loading, setLoading] = useState(false)
  const [animationLoading, setAnimationLoading] = useState(false)
  const [error, setError] = useState<string | null>(null)

  const playback = useAnimationPlayback(animation)
  const { replay, reset } = playback

  useEffect(() => {
    fetchSigns()
      .then(setSigns)
      .catch(() => {
        // supported phrases still appear after a translation attempt
      })
  }, [])

  const loadAnimation = useCallback(async (label: string, recordingId?: string) => {
    setAnimationLoading(true)
    setError(null)
    reset()
    try {
      const data = await fetchAnimation(label, recordingId)
      setAnimation(data)
    } catch (err) {
      setAnimation(null)
      setError(err instanceof Error ? err.message : "Unable to load the recorded animation.")
    } finally {
      setAnimationLoading(false)
    }
  }, [reset])

  const handleTranslate = useCallback(
    async (value: string) => {
      const text = value.trim()
      if (!text) {
        setError("Enter text to translate.")
        return
      }
      setLoading(true)
      setError(null)
      setTranslation(null)
      setAnimation(null)
      try {
        const result = await translateText(text)
        setTranslation(result)
        const unit = result.sign_units[0]
        if (unit?.label && unit.recording_id) {
          await loadAnimation(unit.label, unit.recording_id)
        }
      } catch (err) {
        setError(err instanceof Error ? err.message : "Unable to translate this text.")
      } finally {
        setLoading(false)
      }
    },
    [loadAnimation],
  )

  useEffect(() => {
    if (!incoming) return
    let cancelled = false
    Promise.resolve().then(() => {
      if (!cancelled) void handleTranslate(incoming)
    })
    return () => {
      cancelled = true
    }
  }, [incoming, handleTranslate])

  useEffect(() => {
    if (animation) replay()
  }, [animation, replay])

  const supported = signs.filter((sign) => sign.supported)
  const unit = translation?.sign_units[0] ?? null
  const info = animation?.recording_info ?? null
  const alternatives = info?.available_recordings.filter((r) => r.usable) ?? []

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-6">
        <div className="flex items-center gap-3">
          <button
            onClick={() => window.history.back()}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-black/5"
            aria-label="Go back"
          >
            <ArrowLeft className="h-4.5 w-4.5 text-foreground" />
          </button>
          <div>
            <p className="text-lg font-extrabold tracking-tight text-foreground">Text to NSL</p>
            <p className="text-xs text-muted-foreground">Recorded landmark animation prototype</p>
          </div>
        </div>

        <form
          className="mt-5 rounded-[28px] bg-white p-4 shadow-[0_18px_50px_rgba(128,80,232,0.10)] ring-1 ring-black/5"
          onSubmit={(e) => {
            e.preventDefault()
            void handleTranslate(query)
          }}
        >
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            placeholder="Type a supported phrase, e.g. Hello or Good morning"
            className="min-h-[76px] w-full resize-none bg-transparent text-sm leading-6 text-foreground outline-none placeholder:text-muted-foreground"
          />
          <Button
            type="submit"
            disabled={loading || !query.trim()}
            className="mt-2 h-11 w-full rounded-2xl bg-primary text-sm font-bold hover:bg-primary/90"
          >
            <Sparkles className="mr-2 h-4 w-4" />
            {loading ? "Processing..." : "Translate to Sign"}
          </Button>
        </form>

        {supported.length > 0 && (
          <section className="mt-5">
            <p className="text-xs font-semibold text-muted-foreground">Supported phrases in this prototype</p>
            <div className="mt-2 flex flex-wrap gap-2">
              {supported.map((sign) => (
                <button
                  key={sign.label}
                  onClick={() => {
                    setQuery(sign.phrase)
                    void handleTranslate(sign.phrase)
                  }}
                  className="rounded-full bg-white px-3.5 py-1.5 text-xs font-semibold text-foreground shadow-sm ring-1 ring-black/5 hover:ring-primary/40"
                >
                  {sign.phrase.toUpperCase()}
                </button>
              ))}
            </div>
          </section>
        )}

        {error && (
          <div className="mt-5 flex gap-3 rounded-2xl bg-white p-4 shadow-sm ring-1 ring-red-200">
            <AlertCircle className="h-5 w-5 shrink-0 text-red-500" />
            <div>
              <p className="text-sm font-bold text-foreground">No animation available</p>
              <p className="mt-1 text-xs leading-5 text-muted-foreground">{error}</p>
            </div>
          </div>
        )}

        {animation && (
          <section className="mt-5 rounded-[28px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <div className="flex items-center justify-between">
              <div>
                <p className="text-xs font-semibold text-muted-foreground">Animation</p>
                <p className="text-base font-extrabold text-foreground">
                  {animation.label.replace(/_/g, " ")}
                </p>
              </div>
              <span className="rounded-full bg-secondary px-2.5 py-1 text-[11px] font-semibold text-primary">
                {animation.frame_count} frames · {(animation.duration_ms / 1000).toFixed(1)}s
              </span>
            </div>

            <div className="mt-3 aspect-[4/3] overflow-hidden rounded-2xl ring-1 ring-black/10">
              <LandmarkViewer animation={animation} frameIndex={playback.frameIndex} />
            </div>

            <div className="mt-3 flex items-center gap-2">
              <button
                onClick={playback.playing ? playback.pause : playback.play}
                className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-primary text-white"
                aria-label={playback.playing ? "Pause" : "Play"}
              >
                {playback.playing ? <Pause className="h-4 w-4" /> : <Play className="h-4 w-4" />}
              </button>
              <button
                onClick={playback.replay}
                className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-background text-foreground ring-1 ring-black/5"
                aria-label="Replay"
              >
                <RotateCcw className="h-4 w-4" />
              </button>
              <input
                type="range"
                min={0}
                max={Math.max(0, animation.frame_count - 1)}
                value={playback.frameIndex}
                onChange={(e) => playback.seekIndex(Number(e.target.value))}
                className="flex-1 accent-[hsl(var(--primary))]"
                aria-label="Animation frame"
              />
              <span className="w-14 text-right text-[11px] font-medium text-muted-foreground">
                {(playback.currentTimeMs / 1000).toFixed(1)}s
              </span>
            </div>

            <div className="mt-3 flex items-center justify-between">
              <span className="text-xs text-muted-foreground">
                Frame {playback.frameIndex + 1} / {animation.frame_count}
              </span>
              <div className="flex gap-1">
                {speeds.map((speed) => (
                  <button
                    key={speed}
                    onClick={() => playback.setSpeed(speed)}
                    className={
                      playback.speed === speed
                        ? "rounded-lg bg-primary px-2 py-1 text-[11px] font-bold text-white"
                        : "rounded-lg bg-background px-2 py-1 text-[11px] font-semibold text-muted-foreground"
                    }
                  >
                    {speed}x
                  </button>
                ))}
              </div>
            </div>

            {alternatives.length > 1 && (
              <div className="mt-4 border-t border-black/5 pt-3">
                <label className="text-xs font-semibold text-muted-foreground" htmlFor="recording-select">
                  Recording
                </label>
                <select
                  id="recording-select"
                  value={animation.recording_id}
                  onChange={(e) => void loadAnimation(animation.label, e.target.value)}
                  disabled={animationLoading}
                  className="mt-1.5 w-full rounded-xl bg-background px-3 py-2 text-xs font-medium text-foreground outline-none ring-1 ring-black/5"
                >
                  {alternatives.map((recording) => (
                    <option key={recording.recording_id} value={recording.recording_id}>
                      {recording.recording_id} · {recording.quality_status} · score {recording.quality_score.toFixed(2)}
                    </option>
                  ))}
                </select>
              </div>
            )}

            {info && (
              <div className="mt-4 rounded-2xl bg-background p-3 text-[11px] leading-5 text-muted-foreground">
                <p>
                  <span className="font-semibold text-foreground">Recording:</span> {info.recording_id} ·{" "}
                  {info.selection_reason}
                </p>
                <p>
                  <span className="font-semibold text-foreground">Technical quality:</span>{" "}
                  {info.quality_status} (hands {(info.hand_union_coverage * 100).toFixed(0)}%, face{" "}
                  {(info.face_coverage * 100).toFixed(0)}%, pose {(info.pose_coverage * 100).toFixed(0)}%)
                </p>
                <p>
                  <span className="font-semibold text-foreground">Linguistic validation:</span>{" "}
                  {info.linguistic_validation_status.replace(/_/g, " ")}
                </p>
                <p className="mt-1 text-amber-700">
                  Prototype disclaimer: this replays recorded MediaPipe landmarks after technical quality
                  checks. It is not a linguistically validated, unrestricted English-to-NSL translator.
                </p>
              </div>
            )}
          </section>
        )}

        {unit && !animation && !loading && !animationLoading && !error && (
          <p className="mt-5 text-center text-xs text-muted-foreground">{unit.message}</p>
        )}
      </div>
      <BottomNav />
    </div>
  )
}
