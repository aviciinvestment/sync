import { NavLink } from "react-router-dom"
import { Home, Clock3, Settings } from "lucide-react"
import { cn } from "@/lib/utils"

const navItems = [
  { to: "/", label: "Home", icon: Home },
  { to: "/history", label: "History", icon: Clock3 },
  { to: "/settings", label: "Settings", icon: Settings },
]

export function BottomNav() {
  return (
    <>
      {/* Desktop sidebar navigation */}
      <aside
        aria-label="Primary navigation"
        className="safe-top fixed inset-y-0 left-0 z-40 hidden w-60 flex-col border-r border-black/5 bg-white/95 px-4 py-6 backdrop-blur md:flex"
      >
        <div className="flex items-center gap-3 px-2">
          <span className="inline-flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-primary text-sm font-extrabold text-white shadow-sm shadow-primary/25">
            S
          </span>
          <div className="min-w-0">
            <p className="text-lg font-extrabold leading-none tracking-tight text-foreground">SYNC</p>
            <p className="mt-1 text-[11px] leading-none text-muted-foreground">NSL Translation</p>
          </div>
        </div>

        <nav className="mt-8 flex flex-1 flex-col gap-1.5">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex items-center gap-3 rounded-2xl px-3.5 py-3 text-sm font-semibold transition-colors",
                    isActive
                      ? "bg-secondary text-primary"
                      : "text-muted-foreground hover:bg-background hover:text-foreground",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <Icon className="h-5 w-5 shrink-0" strokeWidth={isActive ? 2.4 : 2} />
                    <span>{item.label}</span>
                  </>
                )}
              </NavLink>
            )
          })}
        </nav>

        <div className="rounded-2xl bg-background px-3.5 py-3 text-[11px] leading-4 text-muted-foreground">
          <p className="font-semibold text-foreground">Prototype Notice</p>
          <p className="mt-1">Only verified recorded NSL signs are played. Unsupported words are never fabricated.</p>
        </div>
      </aside>

      {/* Mobile & Android bottom navigation bar */}
      <nav
        aria-label="Primary navigation"
        className="safe-bottom fixed bottom-0 left-0 right-0 z-50 px-3 pt-2 md:hidden"
      >
        <div className="mx-auto flex max-w-md items-center justify-around rounded-3xl bg-white/95 px-2 py-2 shadow-[0_10px_40px_rgba(128,80,232,0.12)] ring-1 ring-black/5 backdrop-blur">
          {navItems.map((item) => {
            const Icon = item.icon
            return (
              <NavLink
                key={item.to}
                to={item.to}
                end={item.to === "/"}
                className={({ isActive }) =>
                  cn(
                    "flex min-w-0 flex-1 flex-col items-center gap-0.5 rounded-2xl px-2 py-1.5 text-[11px] font-semibold transition-colors",
                    isActive ? "text-primary" : "text-muted-foreground",
                  )
                }
              >
                {({ isActive }) => (
                  <>
                    <span
                      className={cn(
                        "flex h-8 w-8 items-center justify-center rounded-2xl",
                        isActive ? "bg-secondary" : "bg-transparent",
                      )}
                    >
                      <Icon className="h-5 w-5" strokeWidth={isActive ? 2.4 : 2} />
                    </span>
                    <span className="truncate">{item.label}</span>
                  </>
                )}
              </NavLink>
            )
          })}
        </div>
      </nav>
    </>
  )
}
