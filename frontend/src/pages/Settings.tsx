import { useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import { ArrowLeft, Check, ChevronRight, Globe2, Info, Mic, Pencil, Shield, Sparkles, Trash2, UserRound, X } from "lucide-react"
import { fetchHealth, fetchSigns, fetchSpeechConfig } from "@/lib/api"

type SettingsState = {
  displayName: string
  preferredSignLanguage: string
  playbackSpeed: number
  autoTranscribe: boolean
  showSignOutput: boolean
}

const KEY = "sync.settings.v1"
const DEFAULTS: SettingsState = {
  displayName: "SYNC User",
  preferredSignLanguage: "Nigerian Sign Language",
  playbackSpeed: 1,
  autoTranscribe: false,
  showSignOutput: true,
}

function loadSettings(): SettingsState {
  try {
    const raw = localStorage.getItem(KEY)
    if (!raw) return DEFAULTS
    return { ...DEFAULTS, ...JSON.parse(raw) }
  } catch { return DEFAULTS }
}
function saveSettings(s: SettingsState) { localStorage.setItem(KEY, JSON.stringify(s)) }

export function Settings() {
  const navigate = useNavigate()
  const [settings, setSettings] = useState<SettingsState>(loadSettings)
  const [editingName, setEditingName] = useState(false)
  const [nameDraft, setNameDraft] = useState(settings.displayName)
  const [backend, setBackend] = useState<{ ok: boolean; msg: string }>({ ok: false, msg: "Checking..." })
  const [asr, setAsr] = useState<{ provider: string; configured: boolean; model?: string | null } | null>(null)
  const [signCount, setSignCount] = useState<number | null>(null)
  const [micPerm, setMicPerm] = useState<string>("unknown")

  useEffect(() => { saveSettings(settings) }, [settings])

  useEffect(() => {
    (async () => {
      try {
        const h = await fetchHealth()
        setBackend({ ok: h.status === "healthy", msg: h.status === "healthy" ? "Connected" : h.status })
      } catch (e: any) { setBackend({ ok: false, msg: e?.message || "Not reachable" }) }
      try { setAsr(await fetchSpeechConfig()) } catch { setAsr(null) }
      try { const signs = await fetchSigns(); setSignCount(signs.filter(s => s.supported).length) } catch { setSignCount(null) }
      try {
        const p = await (navigator as any).permissions?.query({ name: "microphone" })
        if (p) { setMicPerm(p.state); p.onchange = () => setMicPerm(p.state) } else setMicPerm("prompt")
      } catch { setMicPerm("unknown") }
    })()
  }, [])

  const update = (patch: Partial<SettingsState>) => setSettings(s => ({ ...s, ...patch }))

  const clearLocal = () => {
    localStorage.removeItem(KEY)
    setSettings(DEFAULTS)
    setNameDraft(DEFAULTS.displayName)
    setEditingName(false)
  }

  const requestMic = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach(t => t.stop())
      setMicPerm("granted")
    } catch (e: any) {
      if (e?.name === "NotAllowedError") setMicPerm("denied")
      else setMicPerm("error")
    }
  }

  const Row = ({ icon: Icon, label, value, onClick, danger }: any) => (
    <button onClick={onClick} className="flex w-full items-center gap-3 px-5 py-4 text-left">
      <span className={`flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl ${danger ? "bg-red-50 text-red-600" : "bg-secondary text-primary"}`}>
        <Icon className="h-5 w-5" />
      </span>
      <span className="min-w-0 flex-1">
        <span className={`block text-sm font-semibold ${danger ? "text-red-600" : "text-foreground"}`}>{label}</span>
        <span className="block text-xs text-muted-foreground">{value}</span>
      </span>
      <ChevronRight className="h-5 w-5 shrink-0 text-muted-foreground/60" />
    </button>
  )

  return (
    <div className="min-h-dvh bg-background">
      <div className="mx-auto w-full max-w-md px-5 pt-6 pb-10">
        <header className="flex items-center gap-3">
          <button onClick={() => navigate("/")} className="inline-flex h-10 w-10 items-center justify-center rounded-full bg-white text-foreground shadow-sm ring-1 ring-black/5" aria-label="Back">
            <ArrowLeft className="h-5 w-5" />
          </button>
          <div>
            <p className="text-xs font-semibold uppercase tracking-wider text-muted-foreground">App</p>
            <h1 className="text-2xl font-extrabold tracking-tight text-foreground">Settings</h1>
          </div>
        </header>

        <section className="mt-6 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <div className="flex items-center gap-4">
            <div className="flex h-16 w-16 shrink-0 items-center justify-center rounded-full bg-primary text-xl font-extrabold text-white">S</div>
            <div className="min-w-0 flex-1">
              {editingName ? (
                <div className="flex items-center gap-2">
                  <input value={nameDraft} onChange={(e) => setNameDraft(e.target.value)} className="w-full rounded-xl bg-background px-3 py-2 text-sm outline-none ring-1 ring-black/10" maxLength={40} />
                  <button onClick={() => { update({ displayName: nameDraft.trim() || DEFAULTS.displayName }); setEditingName(false) }} className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-primary text-white"><Check className="h-4 w-4" /></button>
                  <button onClick={() => { setNameDraft(settings.displayName); setEditingName(false) }} className="inline-flex h-9 w-9 items-center justify-center rounded-full bg-background ring-1 ring-black/10"><X className="h-4 w-4" /></button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <p className="truncate text-lg font-bold text-foreground">{settings.displayName}</p>
                  <button onClick={() => setEditingName(true)} className="text-muted-foreground" aria-label="Edit name"><Pencil className="h-4 w-4" /></button>
                </div>
              )}
              <p className="text-sm text-muted-foreground">{settings.preferredSignLanguage}</p>
            </div>
          </div>
        </section>

        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <Row icon={UserRound} label="Display name" value={settings.displayName} onClick={() => { setNameDraft(settings.displayName); setEditingName(true) }} />
          <div className="border-t border-black/5" />
          <Row icon={Globe2} label="Preferred sign language" value={settings.preferredSignLanguage} onClick={() => update({ preferredSignLanguage: settings.preferredSignLanguage === "Nigerian Sign Language" ? "Nigerian Sign Language (NSL)" : "Nigerian Sign Language" })} />
          <div className="border-t border-black/5" />
          <Row icon={Mic} label="Microphone permission" value={micPerm === "granted" ? "Allowed" : micPerm === "denied" ? "Denied (check browser settings)" : micPerm === "prompt" ? "Not requested yet" : micPerm} onClick={requestMic} />
        </section>

        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <div className="px-5 py-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-secondary text-primary"><Sparkles className="h-5 w-5" /></span>
                <div>
                  <p className="text-sm font-semibold text-foreground">Auto-transcribe voice notes</p>
                  <p className="text-xs text-muted-foreground">Transcribe after sending audio</p>
                </div>
              </div>
              <button onClick={() => update({ autoTranscribe: !settings.autoTranscribe })} className={`h-7 w-12 rounded-full p-1 transition ${settings.autoTranscribe ? "bg-primary" : "bg-slate-200"}`} aria-label="Toggle auto transcribe">
                <span className={`block h-5 w-5 rounded-full bg-white transition ${settings.autoTranscribe ? "translate-x-5" : ""}`} />
              </button>
            </div>
          </div>
          <div className="border-t border-black/5 px-5 py-4">
            <div className="flex items-center justify-between gap-3">
              <div className="flex items-center gap-3">
                <span className="flex h-10 w-10 items-center justify-center rounded-2xl bg-secondary text-primary"><Info className="h-5 w-5" /></span>
                <div>
                  <p className="text-sm font-semibold text-foreground">Show sign output</p>
                  <p className="text-xs text-muted-foreground">Display landmark animation when available</p>
                </div>
              </div>
              <button onClick={() => update({ showSignOutput: !settings.showSignOutput })} className={`h-7 w-12 rounded-full p-1 transition ${settings.showSignOutput ? "bg-primary" : "bg-slate-200"}`} aria-label="Toggle sign output">
                <span className={`block h-5 w-5 rounded-full bg-white transition ${settings.showSignOutput ? "translate-x-5" : ""}`} />
              </button>
            </div>
          </div>
          <div className="border-t border-black/5 px-5 py-4">
            <div className="flex items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-foreground">Playback speed</p>
                <p className="text-xs text-muted-foreground">Sign animation speed</p>
              </div>
              <div className="flex gap-1">
                {[0.75, 1, 1.25, 1.5].map((s) => (
                  <button key={s} onClick={() => update({ playbackSpeed: s })} className={`rounded-lg px-2 py-1 text-xs font-semibold ${settings.playbackSpeed === s ? "bg-primary text-white" : "bg-background text-foreground ring-1 ring-black/5"}`}>{s}x</button>
                ))}
              </div>
            </div>
          </div>
        </section>

        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <Row icon={Shield} label="Backend" value={backend.msg} onClick={() => window.location.reload()} />
          <div className="border-t border-black/5" />
          <Row icon={Sparkles} label="Speech recognition" value={asr ? `${asr.provider}${asr.model ? ` (${asr.model})` : ""} - ${asr.configured ? "configured" : "not configured"}` : "Unavailable"} onClick={() => window.location.reload()} />
          <div className="border-t border-black/5" />
          <Row icon={Globe2} label="Supported recorded signs" value={signCount === null ? "Unavailable" : `${signCount} sign(s) available`} onClick={() => window.location.reload()} />
        </section>

        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <Row icon={Trash2} label="Reset local settings" value="Clears saved settings on this device" onClick={clearLocal} danger />
        </section>
      </div>
    </div>
  )
}
