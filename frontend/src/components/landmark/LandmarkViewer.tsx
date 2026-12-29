import { useEffect, useRef } from "react"
import type { AnimationResponse } from "@/types/animation"
import {
  FACE_CLOSED_LOOPS,
  FACE_OPEN_LINES,
  HAND_CONNECTIONS,
  POSE_CONNECTIONS,
  isDetected,
} from "./landmarkTopology"

interface Props {
  animation: AnimationResponse | null
  frameIndex: number
}

function drawPolyline(
  ctx: CanvasRenderingContext2D,
  points: number[][],
  indices: readonly number[],
  closed: boolean,
  mapPoint: (p: readonly number[]) => [number, number],
) {
  ctx.beginPath()
  let started = false
  for (const index of indices) {
    const point = points[index]
    if (!isDetected(point)) {
      started = false
      continue
    }
    const [x, y] = mapPoint(point)
    if (!started) {
      ctx.moveTo(x, y)
      started = true
    } else {
      ctx.lineTo(x, y)
    }
  }
  if (closed) ctx.closePath()
  ctx.stroke()
}

export function LandmarkViewer({ animation, frameIndex }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    if (!canvas) return

    const render = () => {
      const rect = canvas.getBoundingClientRect()
      const dpr = Math.min(window.devicePixelRatio || 1, 2)
      const width = Math.max(1, Math.floor(rect.width))
      const height = Math.max(1, Math.floor(rect.height))
      if (canvas.width !== Math.floor(width * dpr) || canvas.height !== Math.floor(height * dpr)) {
        canvas.width = Math.floor(width * dpr)
        canvas.height = Math.floor(height * dpr)
      }

      const ctx = canvas.getContext("2d")
      if (!ctx) return
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0)
      ctx.clearRect(0, 0, width, height)

      ctx.fillStyle = "#0b0f1a"
      ctx.fillRect(0, 0, width, height)

      ctx.strokeStyle = "rgba(148, 163, 184, 0.06)"
      ctx.lineWidth = 1
      const grid = 32
      for (let x = grid; x < width; x += grid) {
        ctx.beginPath()
        ctx.moveTo(x, 0)
        ctx.lineTo(x, height)
        ctx.stroke()
      }
      for (let y = grid; y < height; y += grid) {
        ctx.beginPath()
        ctx.moveTo(0, y)
        ctx.lineTo(width, y)
        ctx.stroke()
      }

      if (!animation || frameIndex < 0 || frameIndex >= animation.frame_count) return

      const frame = animation.hands[frameIndex]
      const face = animation.face[frameIndex]
      const pose = animation.pose[frameIndex]
      if (!frame || !face || !pose) return

      const pad = Math.min(width, height) * 0.04
      const drawWidth = Math.min(width - pad * 2, (height - pad * 2) * (4 / 3))
      const drawHeight = drawWidth * (3 / 4)
      const offsetX = (width - drawWidth) / 2
      const offsetY = (height - drawHeight) / 2

      const mapPoint = (point: readonly number[]): [number, number] => [
        offsetX + point[0] * drawWidth,
        offsetY + point[1] * drawHeight,
      ]

      const poseVisible = (index: number) =>
        isDetected(pose[index]) && (pose[index].length < 4 || pose[index][3] >= 0.5)

      ctx.lineCap = "round"
      ctx.lineJoin = "round"

      ctx.strokeStyle = "rgba(120, 154, 214, 0.55)"
      ctx.lineWidth = 2
      for (const [a, b] of POSE_CONNECTIONS) {
        if (!poseVisible(a) || !poseVisible(b)) continue
        const [ax, ay] = mapPoint(pose[a])
        const [bx, by] = mapPoint(pose[b])
        ctx.beginPath()
        ctx.moveTo(ax, ay)
        ctx.lineTo(bx, by)
        ctx.stroke()
      }

      ctx.fillStyle = "rgba(158, 186, 238, 0.9)"
      for (let i = 0; i < pose.length; i++) {
        if (!poseVisible(i)) continue
        const [x, y] = mapPoint(pose[i])
        ctx.beginPath()
        ctx.arc(x, y, 2.8, 0, Math.PI * 2)
        ctx.fill()
      }

      const facePresent = face.some(isDetected)
      if (facePresent) {
        ctx.strokeStyle = "rgba(196, 181, 253, 0.45)"
        ctx.lineWidth = 1.1
        for (const loop of FACE_CLOSED_LOOPS) {
          drawPolyline(ctx, face, loop, true, mapPoint)
        }
        for (const line of FACE_OPEN_LINES) {
          drawPolyline(ctx, face, line, false, mapPoint)
        }
        ctx.fillStyle = "rgba(216, 206, 255, 0.55)"
        for (const loop of FACE_CLOSED_LOOPS) {
          for (const index of loop) {
            if (!isDetected(face[index])) continue
            const [x, y] = mapPoint(face[index])
            ctx.beginPath()
            ctx.arc(x, y, 1.2, 0, Math.PI * 2)
            ctx.fill()
          }
        }
      }

      const handColors = ["#a78bfa", "#38bdf8"]
      const poseWristIndices = [16, 15]

      frame.forEach((hand, slot) => {
        if (!hand || !hand.length || !isDetected(hand[0])) return
        const color = handColors[slot] || "#a78bfa"
        const poseWrist = poseWristIndices[slot]
        if (poseWrist !== undefined && poseVisible(poseWrist)) {
          const [hx, hy] = mapPoint(hand[0])
          const [wx, wy] = mapPoint(pose[poseWrist])
          ctx.strokeStyle = `${color}55`
          ctx.lineWidth = 1.2
          ctx.setLineDash([4, 4])
          ctx.beginPath()
          ctx.moveTo(hx, hy)
          ctx.lineTo(wx, wy)
          ctx.stroke()
          ctx.setLineDash([])
        }

        ctx.strokeStyle = color
        ctx.lineWidth = 2.4
        for (const [a, b] of HAND_CONNECTIONS) {
          if (!isDetected(hand[a]) || !isDetected(hand[b])) continue
          const [ax, ay] = mapPoint(hand[a])
          const [bx, by] = mapPoint(hand[b])
          ctx.beginPath()
          ctx.moveTo(ax, ay)
          ctx.lineTo(bx, by)
          ctx.stroke()
        }

        ctx.fillStyle = color
        for (let i = 0; i < hand.length; i++) {
          if (!isDetected(hand[i])) continue
          const [x, y] = mapPoint(hand[i])
          ctx.beginPath()
          ctx.arc(x, y, i === 0 ? 4 : 2.8, 0, Math.PI * 2)
          ctx.fill()
        }
      })
    }

    render()
    const observer = new ResizeObserver(render)
    observer.observe(canvas)
    return () => observer.disconnect()
  }, [animation, frameIndex])

  return <canvas ref={canvasRef} className="h-full w-full" aria-label="Recorded NSL landmark animation" />
}
