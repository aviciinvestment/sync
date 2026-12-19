import { BottomNav } from "@/components/layout/BottomNav"
import { ChevronRight, Globe2, Hand, HelpCircle, Info, SlidersHorizontal, Sparkles, Volume2 } from "lucide-react"

const rows = [
  { icon: Globe2, label: "Preferred sign language", value: "Nigerian Sign Language" },
  { icon: Hand, label: "Avatar preferences", value: "Natural, waist-up view" },
  { icon: Volume2, label: "Playback speed preference", value: "1.0x" },
  { icon: SlidersHorizontal, label: "Accessibility settings", value: "Captions, larger controls" },
  { icon: Sparkles, label: "Language preferences", value: "English (US)" },
  { icon: HelpCircle, label: "Help and support", value: "" },
  { icon: Info, label: "About SYNC", value: "" },
]

export function Profile() {
  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-6">
        <header>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Account</p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">Profile</h1>
        </header>

        <section className="mt-6 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <div className="flex items-center gap-4">
            <img
              src="https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=200&h=200&fit=crop"
              alt="Amara Johnson"
              className="h-16 w-16 rounded-full object-cover"
            />
            <div>
              <p className="text-lg font-bold text-foreground">Amara Johnson</p>
              <p className="text-sm text-muted-foreground">amara.johnson@email.com</p>
            </div>
          </div>
        </section>

        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          {rows.map((row, idx) => {
            const Icon = row.icon
            return (
              <button
                key={row.label}
                className={"flex w-full items-center gap-3 px-5 py-4 text-left " + (idx !== rows.length - 1 ? "border-b border-black/5" : "")}
              >
                <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-secondary text-primary">
                  <Icon className="h-5 w-5" />
                </span>
                <span className="min-w-0 flex-1">
                  <span className="block text-sm font-semibold text-foreground">{row.label}</span>
                  {row.value && <span className="block text-xs text-muted-foreground">{row.value}</span>}
                </span>
                <ChevronRight className="h-5 w-5 text-muted-foreground" />
              </button>
            )
          })}
        </section>
      </div>
      <BottomNav />
    </div>
  )
}
