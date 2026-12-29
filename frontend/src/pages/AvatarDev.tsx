import { lazy, Suspense, useCallback, useMemo, useRef, useState } from "react"
import { Link } from "react-router-dom"
import type { AvatarClipInfo, AvatarStageHandle } from "@/components/avatar/AvatarStage"
import { findIdleIndex } from "@/components/avatar/AvatarAnimationController"

const AvatarStage = lazy(() =>
  import("@/components/avatar/AvatarStage").then((m) => ({ default: m.AvatarStage }))
)

type DemoSequence = {
  translation_id: string
  status: "demo_only"
  animation_sequence: { animation_id: string; duration: number }[]
}

const demoSequence: DemoSequence = {
  translation_id: "example-001",
  status: "demo_only",
  animation_sequence: [
    { animation_id: "Idle_Breathing", duration: 1.5 },
    { animation_id: "Hand_Open", duration: 1.0 },
    { animation_id: "Finger_Articulation", duration: 1.5 },
  ],
}

export function AvatarDev() {
  if (!import.meta.env.DEV) {
    return (
      <div className="min-h-dvh bg-background p-6">
        <p className="text-sm text-foreground">Dev-only page. Run in development mode.</p>
        <Link className="mt-4 inline-block text-primary underline" to="/">Go home</Link>
      </div>
    )
  }

  return <AvatarDevInner />
}

function AvatarDevInner() {
  const apiRef = useRef<AvatarStageHandle | null>(null)
  const [clips, setClips] = useState<AvatarClipInfo[]>([])
  const [status, setStatus] = useState("Loading…")
  const [speed, setSpeed] = useState(1)
  const [selected, setSelected] = useState(0)

  const registerApi = useCallback((api: AvatarStageHandle | null) => {
    apiRef.current = api
  }, [])

  void useMemo(() => new Set(clips.map((c) => c.name)), [clips])

  const playMappedSequence = useCallback(() => {
    const api = apiRef.current
    if (!api || clips.length === 0) {
      setStatus("No clips loaded yet.")
      return
    }
    // Demo mapping: match animation_id to clip name (case-sensitive as in GLB). Unsupported -> message only.
    setStatus("Demo sequence (not NSL): stepping through mapped clip names…")
    let delay = 0
    for (const step of demoSequence.animation_sequence) {
      const idx = clips.findIndex((c) => c.name === step.animation_id)
      window.setTimeout(() => {
        if (idx >= 0) {
          api.playClip(idx)
          setStatus(`Playing mapped clip: ${step.animation_id} (${step.duration}s hint)`)
        } else {
          setStatus(`Unsupported/demo clip id (no match in GLB): ${step.animation_id}`)
        }
      }, delay)
      delay += Math.max(200, step.duration * 1000)
    }
  }, [clips])

  return (
    <div className="min-h-dvh bg-background px-5 py-6">
      <div className="mx-auto max-w-md space-y-4">
        <div className="flex items-center justify-between">
          <h1 className="text-lg font-bold text-foreground">Avatar Dev Test</h1>
          <Link className="text-sm font-semibold text-primary" to="/translate">Back to Translate</Link>
        </div>
        <p className="text-xs text-muted-foreground">{status}</p>
        <div className="overflow-hidden rounded-[24px] bg-white ring-1 ring-black/5">
          <Suspense fallback={<div className="flex h-[360px] items-center justify-center text-sm text-muted-foreground">Loading avatar…</div>}>
            <AvatarStage
              className="h-[360px] w-full"
              timeScale={speed}
              onClipsChange={setClips}
              onStatus={setStatus}
              registerApi={registerApi}
              devTest
            />
          </Suspense>
        </div>
        <div className="rounded-2xl bg-white p-4 ring-1 ring-black/5 space-y-3">
          <div>
            <label className="text-xs font-semibold text-foreground">Clip</label>
            <select
              className="mt-1 w-full rounded-xl border border-black/10 bg-background px-3 py-2 text-sm"
              value={selected}
              onChange={(e) => {
                const v = Number(e.target.value)
                setSelected(v)
                apiRef.current?.playClip(v)
              }}
            >
              {clips.length === 0 ? <option value={0}>No clips</option> : clips.map((c) => (
                <option key={c.index} value={c.index}>{c.name}</option>
              ))}
            </select>
          </div>
          <div className="flex flex-wrap gap-2">
            <button onClick={() => apiRef.current?.playClip(selected)} className="rounded-xl bg-primary px-3 py-2 text-xs font-semibold text-white">Play</button>
            <button onClick={() => apiRef.current?.stop()} className="rounded-xl bg-secondary px-3 py-2 text-xs font-semibold text-primary">Stop</button>
            <button onClick={() => { const i = findIdleIndex(clips); setSelected(i); apiRef.current?.playClip(i) }} className="rounded-xl bg-white px-3 py-2 text-xs font-semibold ring-1 ring-black/10">Reset to idle</button>
            <button onClick={() => apiRef.current?.resetView()} className="rounded-xl bg-white px-3 py-2 text-xs font-semibold ring-1 ring-black/10">Reset camera</button>
          </div>
          <div>
            <label className="text-xs font-semibold text-foreground">Speed {speed.toFixed(2)}x</label>
            <input type="range" min={0.25} max={2} step={0.05} value={speed} onChange={(e) => setSpeed(Number(e.target.value))} className="w-full" />
          </div>
        </div>
        <div className="rounded-2xl bg-white p-4 ring-1 ring-black/5">
          <p className="text-xs font-bold text-foreground">Demo: validated sequence mapping (fake)</p>
          <pre className="mt-2 max-h-40 overflow-auto rounded-lg bg-background p-2 text-[10px] text-foreground">{JSON.stringify(demoSequence, null, 2)}</pre>
          <p className="mt-2 text-[11px] text-muted-foreground">Maps `animation_id` to GLB clip names. Unmatched IDs show an unsupported message (no arbitrary playback).</p>
          <button onClick={playMappedSequence} className="mt-3 rounded-xl bg-primary px-4 py-2 text-xs font-semibold text-white">Run demo sequence mapping</button>
          {clips.length > 0 && (
            <p className="mt-2 text-[10px] text-muted-foreground">GLB has: {clips.map(c => c.name).join(", ")}</p>
          )}
        </div>
      </div>
    </div>
  )
}
