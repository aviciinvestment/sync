import { useMemo, useState } from "react"
import { useNavigate } from "react-router-dom"
import { Mic, Sparkles } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"
import { Button } from "@/components/ui/button"
import { cn } from "@/lib/utils"

const quickPhrases = [
  "Hello!",
  "How are you?",
  "Thank you.",
  "I need help.",
  "Good morning.",
  "Nice to meet you.",
]

const recent = [
  { text: "Hello, how are you today?", lang: "Nigerian Sign Language", time: "Today, 9:24 AM" },
  { text: "Thank you for your help.", lang: "Nigerian Sign Language", time: "Yesterday, 6:10 PM" },
  { text: "Can you please repeat that?", lang: "Nigerian Sign Language", time: "Yesterday, 2:15 PM" },
]

export function Home() {
  const navigate = useNavigate()
  const [text, setText] = useState("")
  const max = 240
  const count = useMemo(() => text.length, [text])

  const goTranslate = (value?: string) => {
    const next = (value ?? text).trim()
    if (!next) return
    navigate("/translate", { state: { text: next } })
  }

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto w-full max-w-md px-5 pt-8">
        <header className="flex items-center justify-between">
          <div className="flex items-center gap-2">
            <span className="inline-flex h-10 w-10 items-center justify-center rounded-2xl bg-primary text-sm font-extrabold text-white">S</span>
            <span className="text-lg font-extrabold tracking-tight text-foreground">SYNC</span>
          </div>
          <button className="flex h-10 w-10 items-center justify-center rounded-full bg-white shadow-sm ring-1 ring-black/5" aria-label="Profile">
            <img
              src="https://images.unsplash.com/photo-1494790108377-be9c29b29330?w=120&h=120&fit=crop"
              alt="Profile"
              className="h-10 w-10 rounded-full object-cover"
            />
          </button>
        </header>

        <section className="mt-8">
          <p className="text-sm font-semibold text-primary">Hello, Amara.</p>
          <h1 className="mt-2 text-[2.1rem] leading-[1.1] font-extrabold tracking-tight text-foreground">
            Communication without barriers.
          </h1>
          <p className="mt-3 text-sm leading-6 text-muted-foreground">Turn your words into sign language.</p>
        </section>

        <section className="mt-7 rounded-[28px] bg-white p-5 shadow-[0_18px_50px_rgba(128,80,232,0.10)] ring-1 ring-black/5">
          <div className="flex items-center justify-between">
            <p className="text-base font-bold text-foreground">Start translating</p>
            <span className="inline-flex items-center gap-1 rounded-full bg-secondary px-2.5 py-1 text-[11px] font-semibold text-primary">
              <Sparkles className="h-3.5 w-3.5" />
              NSL
            </span>
          </div>
          <div className="mt-4 rounded-2xl bg-background p-4 ring-1 ring-black/5">
            <textarea
              value={text}
              onChange={(e) => setText(e.target.value.slice(0, max))}
              placeholder="Type something you want to communicate..."
              className="min-h-[120px] w-full resize-none bg-transparent text-sm leading-6 text-foreground outline-none placeholder:text-muted-foreground"
            />
            <div className="mt-3 flex items-center justify-between">
              <button className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-white text-primary shadow-sm ring-1 ring-black/5" aria-label="Voice input">
                <Mic className="h-4.5 w-4.5" />
              </button>
              <span className="text-xs font-medium text-muted-foreground">{count}/{max}</span>
            </div>
          </div>
          <Button className="mt-4 h-12 w-full rounded-2xl bg-primary text-sm font-bold hover:bg-primary/90" onClick={() => goTranslate()}>
            Translate to Sign Language
          </Button>
        </section>

        <section className="mt-8">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-foreground">Quick phrases</h2>
            <button className="text-xs font-semibold text-primary" onClick={() => navigate("/translate")}>See all</button>
          </div>
          <div className="mt-4 grid grid-cols-2 gap-3">
            {quickPhrases.map((phrase) => (
              <button
                key={phrase}
                onClick={() => goTranslate(phrase)}
                className={cn(
                  "rounded-2xl bg-white px-4 py-4 text-left text-sm font-semibold text-foreground shadow-sm ring-1 ring-black/5 transition hover:ring-primary/30"
                )}
              >
                {phrase}
              </button>
            ))}
          </div>
        </section>

        <section className="mt-8">
          <div className="flex items-center justify-between">
            <h2 className="text-base font-bold text-foreground">Recent translations</h2>
            <button className="text-xs font-semibold text-primary" onClick={() => navigate("/history")}>View history</button>
          </div>
          <div className="mt-4 space-y-3">
            {recent.map((item) => (
              <button
                key={item.text}
                onClick={() => navigate("/translate", { state: { text: item.text } })}
                className="w-full rounded-2xl bg-white p-4 text-left shadow-sm ring-1 ring-black/5"
              >
                <p className="text-sm font-semibold text-foreground">{item.text}</p>
                <div className="mt-2 flex items-center justify-between text-xs text-muted-foreground">
                  <span>{item.lang}</span>
                  <span>{item.time}</span>
                </div>
              </button>
            ))}
          </div>
        </section>
      </div>
      <BottomNav />
    </div>
  )
}
