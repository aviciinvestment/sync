// Helper utilities for avatar animation control (kept minimal; logic lives in AvatarStage)
export type AvatarClipInfo = { name: string; index: number }

export function findIdleIndex(clips: AvatarClipInfo[]): number {
  const idx = clips.findIndex((c) => /idle/i.test(c.name))
  return idx >= 0 ? idx : 0
}
