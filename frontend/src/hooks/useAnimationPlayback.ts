import { useCallback, useEffect, useMemo, useRef, useState } from "react"
import type { AnimationResponse } from "@/types/animation"

const EMPTY_TIMESTAMPS: number[] = []

export function useAnimationPlayback(animation: AnimationResponse | null, opts?: { onEnded?: () => void }) {
  const onEndedRef = useRef<(() => void) | undefined>(undefined)
  useEffect(() => {
    onEndedRef.current = opts?.onEnded
  }, [opts?.onEnded])
  const [frameIndex, setFrameIndex] = useState(0)
  const [playing, setPlaying] = useState(false)
  const [speed, setSpeed] = useState(1)
  const playheadRef = useRef(0)
  const frameIndexRef = useRef(0)
  const lastTickRef = useRef<number | null>(null)

  const timestamps = useMemo(() => animation?.timestamps ?? EMPTY_TIMESTAMPS, [animation])
  const totalDurationMs = animation?.duration_ms ?? 0
  const lastIndex = Math.max(0, (animation?.frame_count ?? 1) - 1)

  const setFrame = useCallback((index: number) => {
    frameIndexRef.current = index
    setFrameIndex(index)
  }, [])

  const reset = useCallback(() => {
    playheadRef.current = 0
    lastTickRef.current = null
    setPlaying(false)
    setFrame(0)
  }, [setFrame])

  const seekIndex = useCallback(
    (index: number) => {
      const clamped = Math.max(0, Math.min(lastIndex, Math.round(index)))
      playheadRef.current = timestamps[clamped] ?? 0
      lastTickRef.current = null
      setFrame(clamped)
    },
    [lastIndex, timestamps, setFrame],
  )

  useEffect(() => {
    if (!playing || !animation || timestamps.length === 0) return
    let rafId = 0
    lastTickRef.current = null

    const tick = (now: number) => {
      if (lastTickRef.current === null) {
        lastTickRef.current = now
        rafId = requestAnimationFrame(tick)
        return
      }
      const elapsed = (now - lastTickRef.current) * speed
      lastTickRef.current = now
      playheadRef.current += elapsed

      if (playheadRef.current >= totalDurationMs) {
        playheadRef.current = totalDurationMs
        setFrame(lastIndex)
        setPlaying(false)
        onEndedRef.current?.()
        return
      }

      let next = frameIndexRef.current
      while (next < lastIndex && (timestamps[next + 1] ?? 0) <= playheadRef.current) {
        next++
      }
      if (next !== frameIndexRef.current) setFrame(next)
      rafId = requestAnimationFrame(tick)
    }

    rafId = requestAnimationFrame(tick)
    return () => {
      cancelAnimationFrame(rafId)
      lastTickRef.current = null
    }
  }, [playing, animation, speed, timestamps, totalDurationMs, lastIndex, setFrame])

  const play = useCallback(() => {
    if (!animation) return
    if (frameIndexRef.current >= lastIndex) {
      playheadRef.current = 0
      setFrame(0)
    }
    lastTickRef.current = null
    setPlaying(true)
  }, [animation, lastIndex, setFrame])

  const pause = useCallback(() => setPlaying(false), [])

  const replay = useCallback(() => {
    playheadRef.current = 0
    lastTickRef.current = null
    setFrame(0)
    setPlaying(true)
  }, [setFrame])

  return {
    frameIndex,
    playing,
    speed,
    setSpeed,
    currentTimeMs: timestamps[frameIndex] ?? 0,
    totalDurationMs,
    seekIndex,
    play,
    pause,
    replay,
    reset,
  }
}
