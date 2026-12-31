import type { ReactNode } from "react"
import { BottomNav } from "@/components/layout/BottomNav"
import { cn } from "@/lib/utils"

interface AppShellProps {
  children: ReactNode
  /** Locks layout height to the dynamic viewport (used by the chat Home page). */
  fixedHeight?: boolean
  className?: string
}

export function AppShell({ children, fixedHeight = false, className }: AppShellProps) {
  return (
    <div
      className={cn(
        "safe-top safe-x bg-background md:pl-60",
        fixedHeight ? "flex h-dvh flex-col overflow-hidden" : "min-h-dvh pb-24 md:pb-8",
        className,
      )}
    >
      {children}
      <BottomNav />
    </div>
  )
}
