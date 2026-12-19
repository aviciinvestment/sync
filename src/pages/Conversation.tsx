import { useState } from "react"
import { useNavigate } from "react-router-dom"
import { ChevronDown, Mic, SendHorizonal } from "lucide-react"
import { BottomNav } from "@/components/layout/BottomNav"
import { cn } from "@/lib/utils"

type Msg = { id: string; role: "user" | "sync"; text: string }

const initial: Msg[] = [
  { id: "1", role: "user", text: "Good morning. How can I help you?" },
  { id: "2", role: "sync", text: "Your sign translation is ready." },
]

export function Conversation() {
  const navigate = useNavigate()
  const [value, setValue] = useState("")
  const [messages, setMessages] = useState<Msg[]>(initial)

  const send = () => {
    const t = value.trim()
    if (!t) return
    setMessages((m) => [...m, { id: String(Date.now()), role: "user", text: t }])
    setValue("")
    window.setTimeout(() => {
      setMessages((m) => [...m, { id: String(Date.now() + 1), role: "sync", text: "Your sign translation is ready." }])
    }, 400)
  }

  return (
    <div className="min-h-dvh bg-background pb-28">
      <div className="mx-auto flex w-full max-w-md flex-col px-5 pt-6">
        <header>
          <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">Translate</p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">Conversation</h1>
        </header>

        <div className="mt-4 inline-flex w-fit items-center gap-2 rounded-full bg-white px-4 py-2 text-xs font-semibold text-foreground shadow-sm ring-1 ring-black/5">
          Nigerian Sign Language
          <ChevronDown className="h-4 w-4 text-muted-foreground" />
        </div>

        <div className="mt-6 space-y-4">
          {messages.map((m) => (
            <div key={m.id} className={cn("flex", m.role === "user" ? "justify-end" : "justify-start")}>
              <div
                className={cn(
                  "max-w-[85%] rounded-[22px] px-4 py-3 text-sm leading-6 shadow-sm ring-1 ring-black/5",
                  m.role === "user" ? "bg-primary text-white" : "bg-white text-foreground"
                )}
              >
                <p className={cn("mb-1 text-[11px] font-semibold", m.role === "user" ? "text-white/80" : "text-muted-foreground")}>
                  {m.role === "user" ? "You" : "SYNC"}
                </p>
                {m.text}
                {m.role === "sync" && (
                  <button
                    onClick={() => navigate("/translate", { state: { text: "Good morning. How can I help you?" } })}
                    className="mt-3 inline-flex w-full items-center justify-center rounded-xl bg-secondary px-3 py-2 text-xs font-bold text-primary"
                  >
                    View Sign Translation
                  </button>
                )}
              </div>
            </div>
          ))}
        </div>

        <div className="mt-8 rounded-[28px] bg-white p-4 shadow-[0_18px_50px_rgba(128,80,232,0.10)] ring-1 ring-black/5">
          <textarea
            value={value}
            onChange={(e) => setValue(e.target.value)}
            placeholder="Type a longer sentence..."
            className="min-h-[100px] w-full resize-none bg-transparent text-sm leading-6 text-foreground outline-none placeholder:text-muted-foreground"
          />
          <div className="mt-3 flex items-center justify-between">
            <button className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-secondary text-primary" aria-label="Voice input">
              <Mic className="h-5 w-5" />
            </button>
            <button
              onClick={send}
              className="inline-flex items-center gap-2 rounded-2xl bg-primary px-5 py-2.5 text-sm font-bold text-white"
            >
              Send
              <SendHorizonal className="h-4 w-4" />
            </button>
          </div>
        </div>
      </div>
      <BottomNav />
    </div>
  )
}
