import { useCallback, useEffect, useRef, useState } from "react"
import * as THREE from "three"
import { OrbitControls } from "three/examples/jsm/controls/OrbitControls.js"
import { GLTFLoader } from "three/examples/jsm/loaders/GLTFLoader.js"

export type AvatarClipInfo = {
  name: string
  index: number
}

export type AvatarStageHandle = {
  getClips: () => AvatarClipInfo[]
  playClip: (index: number) => void
  stop: () => void
  setTimeScale: (scale: number) => void
  resetToIdle: () => void
  resetView: () => void
}

type Props = {
  className?: string
  onClipsChange?: (clips: AvatarClipInfo[]) => void
  onStatus?: (s: string) => void
  registerApi?: (api: AvatarStageHandle | null) => void
  timeScale?: number
  devTest?: boolean
}

export function AvatarStage({ className, onClipsChange, onStatus, registerApi, timeScale = 1, devTest }: Props) {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const [loadError, setLoadError] = useState<string | null>(null)

  const clipsRef = useRef<AvatarClipInfo[]>([])
  const mixerRef = useRef<THREE.AnimationMixer | null>(null)
  const actionsRef = useRef<THREE.AnimationAction[]>([])
  const activeRef = useRef<THREE.AnimationAction | null>(null)
  const controlsRef = useRef<OrbitControls | null>(null)

  const playClip = useCallback((index: number) => {
    const actions = actionsRef.current
    if (!actions.length) return
    const next = actions[index]
    if (!next) return
    if (activeRef.current && activeRef.current !== next) activeRef.current.fadeOut(0.2)
    activeRef.current = next
    next.reset().fadeIn(0.2).play()
    next.setLoop(THREE.LoopRepeat, Infinity)
    next.timeScale = timeScale
  }, [timeScale])

  const stop = useCallback(() => {
    mixerRef.current?.stopAllAction()
    activeRef.current = null
  }, [])

  const resetToIdle = useCallback(() => {
    const clips = clipsRef.current
    const idx = clips.findIndex((c) => /idle/i.test(c.name))
    if (idx >= 0) playClip(idx)
    else if (clips.length > 0) playClip(0)
  }, [playClip])

  useEffect(() => {
    const el = containerRef.current
    if (!el) return

    const scene = new THREE.Scene()
    scene.background = new THREE.Color(0xf0ebff)

    const camera = new THREE.PerspectiveCamera(35, 1, 0.01, 100)
    camera.position.set(0, 1.2, 4.2)

    const renderer = new THREE.WebGLRenderer({ antialias: true })
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
    renderer.outputColorSpace = THREE.SRGBColorSpace
    el.appendChild(renderer.domElement)

    scene.add(new THREE.HemisphereLight(0xddeaff, 0x344052, 2.0))
    const key = new THREE.DirectionalLight(0xffffff, 2.2)
    key.position.set(3, 5, 4)
    scene.add(key)
    const fill = new THREE.DirectionalLight(0x9bbdff, 1.0)
    fill.position.set(-4, 2, -3)
    scene.add(fill)

    const controls = new OrbitControls(camera, renderer.domElement)
    controls.target.set(0, 0.2, 0)
    controls.enableDamping = true
    controlsRef.current = controls

    const clock = new THREE.Clock()
    let raf = 0
    let disposed = false

    const resize = () => {
      const w = el.clientWidth || 320
      const h = el.clientHeight || 360
      camera.aspect = w / h
      camera.updateProjectionMatrix()
      renderer.setSize(w, h, false)
    }
    const ro = new ResizeObserver(resize)
    ro.observe(el)
    resize()

    const loader = new GLTFLoader()
    onStatus?.("Loading avatar…")

    loader.load(
      "/assets/avatars/sync_avatar.glb",
      (gltf) => {
        if (disposed) return
        const avatar = gltf.scene
        avatar.position.set(0, -0.9, 0)
        scene.add(avatar)

        const box = new THREE.Box3().setFromObject(avatar)
        const center = box.getCenter(new THREE.Vector3())
        controls.target.copy(new THREE.Vector3(center.x, center.y + 1.1, center.z))
        controls.update()

        mixerRef.current?.stopAllAction()
        mixerRef.current = new THREE.AnimationMixer(avatar)
        actionsRef.current = (gltf.animations || []).map((clip) => mixerRef.current!.clipAction(clip))
        const clips: AvatarClipInfo[] = (gltf.animations || []).map((c, i) => ({ name: c.name || `Clip ${i + 1}`, index: i }))
        clipsRef.current = clips
        onClipsChange?.(clips)

        if (clips.length > 0) {
          const idleIdx = clips.findIndex((c) => /idle/i.test(c.name))
          const startIdx = idleIdx >= 0 ? idleIdx : 0
          playClip(startIdx)
          onStatus?.(`Loaded ${clips.length} clip(s). Playing: ${clips[startIdx]?.name || "clip"}`)
        } else {
          onStatus?.("Loaded avatar (no animation clips found).")
        }
        setLoadError(null)
      },
      undefined,
      (err) => {
        if (disposed) return
        const msg = (err as { message?: string })?.message || "Failed to load avatar GLB"
        setLoadError(msg)
        onStatus?.(msg)
      }
    )

    const tick = () => {
      if (disposed) return
      const delta = Math.min(clock.getDelta(), 0.05)
      mixerRef.current?.update(delta)
      controls.update()
      renderer.render(scene, camera)
      raf = requestAnimationFrame(tick)
    }
    tick()

    return () => {
      disposed = true
      cancelAnimationFrame(raf)
      ro.disconnect()
      mixerRef.current?.stopAllAction()
      mixerRef.current = null
      actionsRef.current = []
      activeRef.current = null
      controlsRef.current = null
      renderer.dispose()
      if (renderer.domElement.parentElement) renderer.domElement.parentElement.removeChild(renderer.domElement)
    }
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [])

  useEffect(() => {
    if (activeRef.current) activeRef.current.timeScale = timeScale
  }, [timeScale])

  useEffect(() => {
    const api: AvatarStageHandle = {
      getClips: () => clipsRef.current,
      playClip,
      stop,
      setTimeScale: (scale: number) => {
        if (activeRef.current) activeRef.current.timeScale = scale
      },
      resetToIdle,
      resetView: () => {
        controlsRef.current?.reset?.()
      },
    }
    registerApi?.(api)
    return () => registerApi?.(null)
  }, [playClip, stop, resetToIdle, registerApi])

  return (
    <div className={className}>
      {loadError ? (
        <div className="flex h-full min-h-[320px] items-center justify-center rounded-2xl bg-white/60 p-4 text-center text-sm text-foreground">
          <div>
            <p className="font-semibold">Avatar failed to load</p>
            <p className="mt-1 text-xs text-muted-foreground">{loadError}. Check /assets/avatars/sync_avatar.glb</p>
          </div>
        </div>
      ) : (
        <div ref={containerRef} className="h-full w-full min-h-[320px]" />
      )}
      {devTest && (
        <div className="mt-2 text-[10px] text-muted-foreground">Dev test mode: orbit/zoom enabled. Use controls above.</div>
      )}
    </div>
  )
}
