import { useCallback, useEffect, useState } from "react"
import {
  Check,
  Globe2,
  Info,
  Mic,
  Pencil,
  RefreshCw,
  Server,
  Shield,
  Sparkles,
  Trash2,
  X,
} from "lucide-react"
import { AppShell } from "@/components/layout/AppShell"
import { fetchHealth, fetchSigns, fetchSpeechConfig } from "@/lib/api"
import { API_BASE } from "@/lib/apiConfig"
import { DEFAULT_SETTINGS, loadSettings, resetSettings, saveSettings } from "@/lib/settings"
import type { AppSettings } from "@/lib/settings"

interface ToggleRowProps {
  title: string
  description: string
  enabled: boolean
  onToggle: () => void
}

function ToggleRow({ title, description, enabled, onToggle }: ToggleRowProps) {
  return (
    <div className="flex items-center justify-between gap-3 px-5 py-4">
      <div className="min-w-0">
        <p className="text-sm font-semibold text-foreground">{title}</p>
        <p className="text-xs text-muted-foreground">{description}</p>
      </div>
      <button
        type="button"
        role="switch"
        aria-checked={enabled}
        onClick={onToggle}
        className={`h-7 w-12 shrink-0 rounded-full p-1 transition ${
          enabled ? "bg-primary" : "bg-slate-200"
        }`}
      >
        <span
          className={`block h-5 w-5 rounded-full bg-white shadow-sm transition ${
            enabled ? "translate-x-5" : ""
          }`}
        />
      </button>
    </div>
  )
}

export function Settings() {
  const [settings, setSettings] = useState<AppSettings>(() => loadSettings())
  const [editingName, setEditingName] = useState(false)
  const [nameDraft, setNameDraft] = useState(settings.displayName)
  const [confirmReset, setConfirmReset] = useState(false)

  const [checking, setChecking] = useState(false)
  const [backend, setBackend] = useState<{ ok: boolean; msg: string }>({
    ok: false,
    msg: "Checking...",
  })
  const [asr, setAsr] = useState<{
    provider: string
    configured: boolean
    model?: string | null
  } | null>(null)
  const [signCount, setSignCount] = useState<number | null>(null)
  const [micPerm, setMicPerm] = useState<string>("unknown")

  useEffect(() => {
    saveSettings(settings)
  }, [settings])

  const refreshDiagnostics = useCallback(async () => {
    setChecking(true)
    try {
      const h = await fetchHealth()
      setBackend({
        ok: h.status === "healthy",
        msg: h.status === "healthy" ? "Connected" : h.status,
      })
    } catch (e) {
      setBackend({
        ok: false,
        msg: e instanceof Error ? e.message : "Not reachable",
      })
    }
    try {
      setAsr(await fetchSpeechConfig())
    } catch {
      setAsr(null)
    }
    try {
      const signs = await fetchSigns()
      setSignCount(signs.filter((s) => s.supported).length)
    } catch {
      setSignCount(null)
    }
    try {
      const p = await navigator.permissions?.query({ name: "microphone" as PermissionName })
      if (p) {
        setMicPerm(p.state)
        p.onchange = () => setMicPerm(p.state)
      } else {
        setMicPerm("prompt")
      }
    } catch {
      setMicPerm("unknown")
    }
    setChecking(false)
  }, [])

  useEffect(() => {
    void refreshDiagnostics()
  }, [refreshDiagnostics])

  const update = (patch: Partial<AppSettings>) => setSettings((s) => ({ ...s, ...patch }))

  const requestMic = async () => {
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      stream.getTracks().forEach((t) => t.stop())
      setMicPerm("granted")
    } catch (e) {
      const err = e as DOMException
      setMicPerm(err?.name === "NotAllowedError" ? "denied" : "error")
    }
  }

  const handleReset = () => {
    const defaults = resetSettings()
    setSettings(defaults)
    setNameDraft(defaults.displayName)
    setEditingName(false)
    setConfirmReset(false)
  }

  const initial = (settings.displayName.trim()[0] || "S").toUpperCase()

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-2xl px-4 pt-5 md:px-6 md:pt-8">
        <header>
          <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
            Profile & Preferences
          </p>
          <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">Settings</h1>
          <p className="mt-1 text-xs text-muted-foreground">
            Local profile, translation preferences, audio, and backend diagnostics.
          </p>
        </header>

        {/* Local profile */}
        <section className="mt-5 rounded-[28px] bg-white p-5 shadow-sm ring-1 ring-black/5">
          <div className="flex items-center gap-4">
            <div className="flex h-14 w-14 shrink-0 items-center justify-center rounded-full bg-primary text-xl font-extrabold text-white">
              {initial}
            </div>
            <div className="min-w-0 flex-1">
              {editingName ? (
                <div className="flex items-center gap-2">
                  <input
                    value={nameDraft}
                    onChange={(e) => setNameDraft(e.target.value)}
                    onKeyDown={(e) => {
                      if (e.key === "Enter") {
                        update({ displayName: nameDraft.trim() || DEFAULT_SETTINGS.displayName })
                        setEditingName(false)
                      }
                      if (e.key === "Escape") {
                        setNameDraft(settings.displayName)
                        setEditingName(false)
                      }
                    }}
                    maxLength={40}
                    autoFocus
                    className="min-w-0 flex-1 rounded-xl bg-background px-3 py-2 text-sm outline-none ring-1 ring-primary/40"
                  />
                  <button
                    onClick={() => {
                      update({ displayName: nameDraft.trim() || DEFAULT_SETTINGS.displayName })
                      setEditingName(false)
                    }}
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-white"
                    aria-label="Save display name"
                  >
                    <Check className="h-4 w-4" />
                  </button>
                  <button
                    onClick={() => {
                      setNameDraft(settings.displayName)
                      setEditingName(false)
                    }}
                    className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-background ring-1 ring-black/10"
                    aria-label="Cancel edit"
                  >
                    <X className="h-4 w-4" />
                  </button>
                </div>
              ) : (
                <div className="flex items-center gap-2">
                  <p className="truncate text-base font-bold text-foreground">
                    {settings.displayName}
                  </p>
                  <button
                    onClick={() => {
                      setNameDraft(settings.displayName)
                      setEditingName(true)
                    }}
                    className="text-muted-foreground hover:text-primary"
                    aria-label="Edit display name"
                  >
                    <Pencil className="h-4 w-4" />
                  </button>
                </div>
              )}
              <p className="mt-0.5 text-xs text-muted-foreground">
                {settings.preferredSignLanguage} · Local profile (no account login)
              </p>
            </div>
          </div>
        </section>

        {/* Playback & translation preferences */}
        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <div className="border-b border-black/5 px-5 py-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
              Translation & Animation
            </p>
          </div>
          <ToggleRow
            title="Auto-translate recorded voice notes"
            description="Send voice notes directly after stopping the mic"
            enabled={settings.autoTranscribe}
            onToggle={() => update({ autoTranscribe: !settings.autoTranscribe })}
          />
          <div className="border-t border-black/5">
            <ToggleRow
              title="Show sign animation viewer"
              description="Open recorded NSL landmark animations automatically"
              enabled={settings.showSignOutput}
              onToggle={() => update({ showSignOutput: !settings.showSignOutput })}
            />
          </div>
          <div className="border-t border-black/5">
            <ToggleRow
              title="Show context & ambiguity details"
              description="Display speaker intent, resolved references, and warnings"
              enabled={settings.showContextDetails}
              onToggle={() => update({ showContextDetails: !settings.showContextDetails })}
            />
          </div>
          <div className="border-t border-black/5 px-5 py-4">
            <div className="flex flex-wrap items-center justify-between gap-3">
              <div>
                <p className="text-sm font-semibold text-foreground">Default playback speed</p>
                <p className="text-xs text-muted-foreground">Sign animation speed</p>
              </div>
              <div className="flex gap-1">
                {[0.5, 0.75, 1, 1.25, 1.5].map((s) => (
                  <button
                    key={s}
                    onClick={() => update({ playbackSpeed: s })}
                    className={`rounded-lg px-2.5 py-1 text-xs font-semibold ${
                      settings.playbackSpeed === s
                        ? "bg-primary text-white"
                        : "bg-background text-foreground ring-1 ring-black/5"
                    }`}
                  >
                    {s}x
                  </button>
                ))}
              </div>
            </div>
          </div>
        </section>

        {/* Audio & Microphone */}
        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <div className="border-b border-black/5 px-5 py-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
              Audio & Microphone
            </p>
          </div>
          <button
            onClick={() => void requestMic()}
            className="flex w-full items-center gap-3 px-5 py-4 text-left hover:bg-background/50"
          >
            <span className="flex h-10 w-10 shrink-0 items-center justify-center rounded-2xl bg-secondary text-primary">
              <Mic className="h-5 w-5" />
            </span>
            <span className="min-w-0 flex-1">
              <span className="block text-sm font-semibold text-foreground">
                Microphone permission
              </span>
              <span className="block text-xs text-muted-foreground">
                {micPerm === "granted"
                  ? "Allowed"
                  : micPerm === "denied"
                    ? "Denied — enable in app or browser settings"
                    : micPerm === "prompt"
                      ? "Tap to request microphone access"
                      : micPerm}
              </span>
            </span>
            <span className="rounded-full bg-background px-2.5 py-1 text-[11px] font-semibold text-foreground ring-1 ring-black/5">
              Check
            </span>
          </button>
        </section>

        {/* Backend & System Status */}
        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <div className="flex items-center justify-between border-b border-black/5 px-5 py-3">
            <p className="text-[11px] font-bold uppercase tracking-wider text-muted-foreground">
              Backend Connection
            </p>
            <button
              onClick={() => void refreshDiagnostics()}
              className="inline-flex items-center gap-1 text-[11px] font-semibold text-primary"
            >
              <RefreshCw className={`h-3 w-3 ${checking ? "animate-spin" : ""}`} />
              Refresh
            </button>
          </div>
          <div className="divide-y divide-black/5">
            <div className="flex items-center gap-3 px-5 py-3.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-secondary text-primary">
                <Server className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-foreground">API endpoint</p>
                <p className="truncate text-xs text-muted-foreground">{API_BASE}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 px-5 py-3.5">
              <span
                className={`flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl ${
                  backend.ok ? "bg-emerald-50 text-emerald-700" : "bg-red-50 text-red-600"
                }`}
              >
                <Shield className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-foreground">Backend status</p>
                <p className="text-xs text-muted-foreground">{backend.msg}</p>
              </div>
            </div>
            <div className="flex items-center gap-3 px-5 py-3.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-secondary text-primary">
                <Sparkles className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-foreground">Speech recognition (ASR)</p>
                <p className="text-xs text-muted-foreground">
                  {asr
                    ? `${asr.provider}${asr.model ? ` (${asr.model})` : ""} · ${
                        asr.configured ? "Configured" : "Not configured"
                      }`
                    : "Unavailable"}
                </p>
              </div>
            </div>
            <div className="flex items-center gap-3 px-5 py-3.5">
              <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-secondary text-primary">
                <Globe2 className="h-4 w-4" />
              </span>
              <div className="min-w-0 flex-1">
                <p className="text-sm font-semibold text-foreground">Supported recorded signs</p>
                <p className="text-xs text-muted-foreground">
                  {signCount === null ? "Unavailable" : `${signCount} sign(s) ready for playback`}
                </p>
              </div>
            </div>
          </div>
        </section>

        {/* App info & reset */}
        <section className="mt-5 overflow-hidden rounded-[28px] bg-white shadow-sm ring-1 ring-black/5">
          <div className="flex items-start gap-3 px-5 py-4">
            <span className="flex h-9 w-9 shrink-0 items-center justify-center rounded-2xl bg-secondary text-primary">
              <Info className="h-4 w-4" />
            </span>
            <div className="min-w-0 text-xs leading-5 text-muted-foreground">
              <p className="text-sm font-semibold text-foreground">About SYNC (Milestone 4.4)</p>
              <p className="mt-1">
                SYNC is an English-to-Nigerian Sign Language translation prototype. Conversations are
                saved to PostgreSQL without multi-user login or account isolation.
              </p>
            </div>
          </div>
          <div className="border-t border-black/5 px-5 py-3">
            {confirmReset ? (
              <div className="flex items-center justify-between gap-2 text-xs text-red-700">
                <span className="font-medium">Reset saved preferences on this device?</span>
                <div className="flex gap-1.5">
                  <button
                    onClick={handleReset}
                    className="rounded-lg bg-red-600 px-2.5 py-1 font-semibold text-white"
                  >
                    Reset
                  </button>
                  <button
                    onClick={() => setConfirmReset(false)}
                    className="rounded-lg bg-background px-2.5 py-1 font-semibold text-foreground ring-1 ring-black/10"
                  >
                    Cancel
                  </button>
                </div>
              </div>
            ) : (
              <button
                onClick={() => setConfirmReset(true)}
                className="flex w-full items-center gap-3 py-1 text-left text-red-600"
              >
                <Trash2 className="h-4 w-4" />
                <span className="text-sm font-semibold">Reset local settings</span>
              </button>
            )}
          </div>
        </section>
      </div>
    </AppShell>
  )
}
