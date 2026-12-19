import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { Play, Search, SlidersHorizontal } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"

const items = [
  { id: "1", text: "Hello, how are you today?", lang: "Nigerian Sign Language", date: "Mar 14, 2026 • 9:24 AM" },
  { id: "2", text: "Thank you for your help.", lang: "Nigerian Sign Language", date: "Mar 13, 2026 • 6:10 PM" },
  { id: "3", text: "Can you please repeat that?", lang: "Nigerian Sign Language", date: "Mar 13, 2026 • 2:15 PM" },
  { id: "4", text: "Where is the nearest clinic?", lang: "Nigerian Sign Language", date: "Mar 12, 2026 • 11:02 AM" },
]

export function History() {
  const navigate = useNavigate()
  const [q, setQ] = useState("")

  const filtered = items.filter((i) => i.text.toLowerCase().includes(q.toLowerCase()))

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-6">
        <header>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Library</p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">Translation history</h1>
          <p className="mt-2 text-sm text-muted-foreground">Replay any sentence you translated before.</p>
        </header>

        <div className="mt-5 flex items-center gap-3">
          <div className="flex flex-1 items-center gap-2 rounded-2xl bg-white px-4 py-3 shadow-sm ring-1 ring-black/5">
            <Search className="h-4 w-4 text-muted-foreground" />
            <input
              value={q}
              onChange={(e) => setQ(e.target.value)}
              placeholder="Search translations"
              className="w-full bg-transparent text-sm text-foreground outline-none placeholder:text-muted-foreground"
            />
          </div>
          <button className="flex h-11 w-11 items-center justify-center rounded-2xl bg-white shadow-sm ring-1 ring-black/5" aria-label="Filter">
            <SlidersHorizontal className="h-5 w-5 text-foreground" />
          </button>
        </div>

        <div className="mt-6 space-y-3">
          {filtered.map((item) => (
            <div key={item.id} className="rounded-[24px] bg-white p-4 shadow-sm ring-1 ring-black/5">
              <div className="flex items-start justify-between gap-3">
                <div className="min-w-0">
                  <p className="text-sm font-semibold leading-6 text-foreground">{item.text}</p>
                  <p className="mt-2 text-xs text-muted-foreground">{item.lang}</p>
                  <p className="mt-1 text-[11px] text-muted-foreground">{item.date}</p>
                </div>
                <button
                  onClick={() => navigate("/translate", { state: { text: item.text } })}
                  className="flex h-11 w-11 shrink-0 items-center justify-center rounded-full bg-primary text-white shadow-md shadow-primary/20"
                  aria-label="Replay"
                >
                  <Play className="h-5 w-5 translate-x-px" />
                </button>
              </div>
            </div>
          ))}
        </div>
      </div>
      <BottomNav />
    </div>
  )
}
