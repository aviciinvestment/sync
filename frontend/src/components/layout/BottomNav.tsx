import { NavLink } from "react-router-dom"
import { Home, Languages, Mic, Clock3, User } from "lucide-react"
import { cn } from "@/lib/utils"

const items = [
  { to: "/", label: "Home", icon: Home },
  { to: "/translate", label: "Translate", icon: Languages },
  { to: "/conversation", label: "Speech", icon: Mic },
  { to: "/history", label: "History", icon: Clock3 },
  { to: "/profile", label: "Profile", icon: User },
]

export function BottomNav() {
  return (
    <nav className="fixed bottom-0 left-0 right-0 z-50 px-4 pb-4 pt-2">
      <div className="mx-auto flex max-w-md items-center justify-around rounded-3xl bg-white/95 px-2 py-3 shadow-[0_10px_40px_rgba(128,80,232,0.12)] ring-1 ring-black/5 backdrop-blur">
        {items.map((item) => {
          const Icon = item.icon
          return (
            <NavLink
              key={item.to}
              to={item.to}
              end={item.to === "/"}
              className={({ isActive }) =>
                cn(
                  "flex min-w-0 flex-1 flex-col items-center gap-1 rounded-2xl px-2 py-2 text-[11px] font-semibold transition-colors",
                  isActive ? "text-primary" : "text-muted-foreground"
                )
              }
            >
              {({ isActive }) => (
                <>
                  <span
                    className={cn(
                      "flex h-9 w-9 items-center justify-center rounded-2xl",
                      isActive ? "bg-secondary" : "bg-transparent"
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
  )
}
