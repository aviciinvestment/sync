import { lazy, Suspense, useCallback, useEffect, useMemo, useRef, useState } from "react"
import { useLocation, useNavigate } from "react-router-dom"
import { ArrowLeft, ChevronDown, Pause, Play, RotateCcw, Settings2, SkipBack, SkipForward, Gauge } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"
import { cn } from "@/lib/utils"
import type { AvatarClipInfo, AvatarStageHandle } from "@/components/avatar/AvatarStage"

const AvatarStage = lazy(() =>
  import("@/components/avatar/AvatarStage").then((m) => ({ default: m.AvatarStage }))
)

const defaultText = "Hello, how are you today?"
const segments = ["Hello", "how are you", "today"]

export function TranslateExperience() {
  const navigate = useNavigate()
  const location = useLocation()
  const textFromState = (location.state as { text?: string } | null)?.text
  const sourceText = textFromState?.trim() || defaultText

  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const [activeSeg, setActiveSeg] = useState(0)
  const progress = useMemo(() => ((activeSeg + 1) / segments.length) * 100, [activeSeg])

  const avatarApiRef = useRef<AvatarStageHandle | null>(null)
  const [clips, setClips] = useState<AvatarClipInfo[]>([])
  const [selectedClip, setSelectedClip] = useState<number>(0)
  const [avatarStatus, setAvatarStatus] = useState<string>("Loading avatar…")
  const [showDev, setShowDev] = useState(false)

  useEffect(() => {
    if (!playing) return
    const id = window.setInterval(() => {
      setActiveSeg((s) => (s + 1 >= segments.length ? 0 : s + 1))
    }, 1200 / speed)
    return () => window.clearInterval(id)
  }, [playing, speed])

  const registerApi = useCallback((api: AvatarStageHandle | null) => {
    avatarApiRef.current = api
  }, [])

  const onClipsChange = useCallback((next: AvatarClipInfo[]) => {
    setClips(next)
    setSelectedClip(0)
  }, [])

  const onStatus = useCallback((s: string) => {
    setAvatarStatus(s)
  }, [])

  const handlePlay = () => {
    setPlaying(true)
    if (clips.length > 0) {
      avatarApiRef.current?.playClip(selectedClip)
    }
  }

  const handlePause = () => {
    setPlaying(false)
    avatarApiRef.current?.stop()
  }

  const handleReplay = () => {
    setPlaying(false)
    setActiveSeg(0)
    avatarApiRef.current?.stop()
    // small timeout to allow stop, then play selected clip
    window.setTimeout(() => {
      if (clips.length > 0) {
        avatarApiRef.current?.playClip(selectedClip)
        setPlaying(true)
      }
    }, 50)
  }

  const handleResetIdle = () => {
    setPlaying(false)
    avatarApiRef.current?.resetToIdle()
  }

  const handleClipChange = (idx: number) => {
    setSelectedClip(idx)
    if (clips[idx]) {
      avatarApiRef.current?.playClip(idx)
      setPlaying(true)
    }
  }

  const devMode = import.meta.env.DEV

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-6">
        <header className="flex items-center justify-between">
          <button onClick={() => navigate(-1)} className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-black/5" aria-label="Back">
            <ArrowLeft className="h-5 w-5 text-foreground" />
          </button>
          <div className="text-center">
            <p className="text-sm font-bold text-foreground">Sign Translation</p>
          </div>
          <button
            onClick={() => setShowDev((v) => !v)}
            className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-black/5"
            aria-label="Settings"
          >
            <Settings2 className="h-5 w-5 text-foreground" />
          </button>
        </header>

        <div className="mt-4 inline-flex items-center gap-2 rounded-full bg-white px-4 py-2 text-xs font-semibold text-foreground shadow-sm ring-1 ring-black/5">
          Nigerian Sign Language
          <ChevronDown className="h-4 w-4 text-muted-foreground" />
        </div>

        <section className="mt-5 overflow-hidden rounded-[32px] bg-[radial-gradient(circle_at_top,_#e9e2ff_0%,_#f0ebff_45%,_#ffffff_100%)] p-4 shadow-[0_18px_50px_rgba(128,80,232,0.12)] ring-1 ring-black/5">
          <div className="relative min-h-[360px] overflow-hidden rounded-[26px] bg-[linear-gradient(180deg,rgba(240,235,255,0.6)_0%,rgba(255,255,255,0.9)_100%)]">
            <Suspense
              fallback={
                <div className="flex h-[380px] w-full items-center justify-center text-sm text-muted-foreground">
                  Loading avatar…
                </div>
              }
            >
              <AvatarStage
                className="h-[380px] w-full"
                timeScale={speed}
                onClipsChange={onClipsChange}
                onStatus={onStatus}
                registerApi={registerApi}
                devTest={devMode}
              />
            </Suspense>
            <div className="pointer-events-none absolute inset-x-0 bottom-0 h-16 bg-gradient-to-t from-white/70 to-transparent" />
            <div className="absolute left-4 top-4 rounded-full bg-white/90 px-3 py-1 text-[11px] font-semibold text-primary shadow-sm">
              3D avatar (prototype)
            </div>
          </div>
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">{avatarStatus}</p>
        </section>

        {devMode && showDev && (
          <section className="mt-4 rounded-[24px] bg-white p-4 shadow-sm ring-1 ring-black/5">
            <p className="text-xs font-bold uppercase tracking-wide text-muted-foreground">Dev avatar testing</p>
            <p className="mt-1 text-[11px] text-muted-foreground">Not shown to end users in production builds. Use to inspect GLB clips.</p>
            <div className="mt-3 space-y-3">
              <div>
                <label className="text-[11px] font-semibold text-foreground">Animation clip</label>
                <select
                  className="mt-1 w-full rounded-xl border border-black/10 bg-background px-3 py-2 text-sm"
                  value={selectedClip}
                  onChange={(e) => handleClipChange(Number(e.target.value))}
                >
                  {clips.length === 0 ? <option value={0}>No clips</option> : clips.map((c) => (
                    <option key={c.index} value={c.index}>{c.name}</option>
                  ))}
                </select>
              </div>
              <div className="flex flex-wrap gap-2">
                <button onClick={handlePlay} className="rounded-xl bg-primary px-3 py-2 text-xs font-semibold text-white">Play</button>
                <button onClick={handlePause} className="rounded-xl bg-secondary px-3 py-2 text-xs font-semibold text-primary">Stop</button>
                <button onClick={handleResetIdle} className="rounded-xl bg-white px-3 py-2 text-xs font-semibold text-foreground ring-1 ring-black/10">Reset to idle</button>
                <button onClick={() => avatarApiRef.current?.resetView()} className="rounded-xl bg-white px-3 py-2 text-xs font-semibold text-foreground ring-1 ring-black/10">Reset camera</button>
              </div>
            </div>
          </section>
        )}

        <section className="mt-5 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <div className="flex items-center justify-between">
            <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Playback</p>
            <span className="inline-flex items-center gap-1 text-xs font-semibold text-muted-foreground">
              <Gauge className="h-4 w-4" /> {speed.toFixed(1)}x
            </span>
          </div>

          <div className="mt-4 flex items-center justify-center gap-3">
            <button onClick={() => setActiveSeg((s) => Math.max(0, s - 1))} className="flex h-11 w-11 items-center justify-center rounded-full bg-secondary text-primary" aria-label="Previous">
              <SkipBack className="h-5 w-5" />
            </button>
            <button
              onClick={() => (playing ? handlePause() : handlePlay())}
              className="flex h-14 w-14 items-center justify-center rounded-full bg-primary text-white shadow-lg shadow-primary/25"
              aria-label={playing ? "Pause" : "Play"}
            >
              {playing ? <Pause className="h-6 w-6" /> : <Play className="h-6 w-6 translate-x-0.5" />}
            </button>
            <button onClick={() => setActiveSeg((s) => Math.min(segments.length - 1, s + 1))} className="flex h-11 w-11 items-center justify-center rounded-full bg-secondary text-primary" aria-label="Next">
              <SkipForward className="h-5 w-5" />
            </button>
            <button onClick={handleReplay} className="flex h-11 w-11 items-center justify-center rounded-full bg-white text-foreground ring-1 ring-black/5" aria-label="Replay">
              <RotateCcw className="h-5 w-5" />
            </button>
          </div>

          <div className="mt-5">
            <div className="h-2 w-full rounded-full bg-secondary">
              <div className="h-2 rounded-full bg-primary transition-all" style={{ width: `${progress}%` }} />
            </div>
            <div className="mt-2 flex items-center justify-between text-[11px] font-medium text-muted-foreground">
              <span>Segment {activeSeg + 1} of {segments.length}</span>
              <span>{Math.round(progress)}%</span>
            </div>
          </div>

          <div className="mt-4 flex items-center justify-center gap-2">
            {[0.75, 1, 1.25].map((s) => (
              <button
                key={s}
                onClick={() => setSpeed(s)}
                className={cn(
                  "rounded-full px-3 py-1.5 text-xs font-semibold ring-1 ring-black/5",
                  speed === s ? "bg-primary text-white" : "bg-white text-foreground"
                )}
              >
                {s}x
              </button>
            ))}
          </div>
        </section>

        <section className="mt-5 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Your text</p>
          <p className="mt-2 text-base font-semibold leading-7 text-foreground">“{sourceText}”</p>
          <p className="mt-3 text-[11px] leading-5 text-muted-foreground">
            Demo only: current animations are not verified Nigerian Sign Language. A future validated NSL animation sequence will drive the avatar.
          </p>
        </section>

        <section className="mt-5 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <p className="text-xs font-semibold uppercase tracking-wide text-muted-foreground">Sign sequence</p>
          <div className="mt-3 flex flex-wrap gap-2">
            {segments.map((seg, idx) => (
              <button
                key={seg}
                onClick={() => setActiveSeg(idx)}
                className={cn(
                  "rounded-full px-4 py-2 text-xs font-semibold ring-1 transition",
                  activeSeg === idx ? "bg-secondary text-primary ring-primary/20" : "bg-background text-foreground ring-black/5"
                )}
              >
                {seg}
              </button>
            ))}
          </div>
        </section>
      </div>
      <BottomNav />
    </div>
  )
}
