import { useCallback, useEffect, useState } from "react"
import { useNavigate } from "react-router-dom"
import {
  Check,
  Loader2,
  MessageSquare,
  Pencil,
  Plus,
  RefreshCw,
  Search,
  Trash2,
  X,
} from "lucide-react"
import { AppShell } from "@/components/layout/AppShell"
import { Button } from "@/components/ui/button"
import { deleteConversation, listConversations, renameConversation } from "@/lib/api"
import type { ConversationSummary } from "@/types/animation"

function formatUpdated(iso?: string | null): string {
  if (!iso) return ""
  const date = new Date(iso)
  if (Number.isNaN(date.getTime())) return ""
  return date.toLocaleString(undefined, {
    month: "short",
    day: "numeric",
    hour: "numeric",
    minute: "2-digit",
  })
}

export function History() {
  const navigate = useNavigate()
  const [items, setItems] = useState<ConversationSummary[]>([])
  const [query, setQuery] = useState("")
  const [loading, setLoading] = useState(true)
  const [error, setError] = useState<string | null>(null)

  const [renamingId, setRenamingId] = useState<string | null>(null)
  const [renameDraft, setRenameDraft] = useState("")
  const [confirmDeleteId, setConfirmDeleteId] = useState<string | null>(null)
  const [busyId, setBusyId] = useState<string | null>(null)

  const fetchAll = useCallback(async () => {
    setLoading(true)
    setError(null)
    try {
      const list = await listConversations()
      setItems(list)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not load conversation history.")
    } finally {
      setLoading(false)
    }
  }, [])

  useEffect(() => {
    void fetchAll()
  }, [fetchAll])

  const filtered = items.filter((item) =>
    item.title.toLowerCase().includes(query.trim().toLowerCase()),
  )

  const startRename = (item: ConversationSummary) => {
    setConfirmDeleteId(null)
    setRenamingId(item.id)
    setRenameDraft(item.title)
  }

  const commitRename = async (id: string) => {
    const clean = renameDraft.trim()
    if (!clean) return
    setBusyId(id)
    setError(null)
    try {
      const updated = await renameConversation(id, clean)
      setItems((prev) => prev.map((it) => (it.id === id ? { ...it, title: updated.title } : it)))
      setRenamingId(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not rename conversation.")
    } finally {
      setBusyId(null)
    }
  }

  const commitDelete = async (id: string) => {
    setBusyId(id)
    setError(null)
    try {
      await deleteConversation(id)
      setItems((prev) => prev.filter((it) => it.id !== id))
      setConfirmDeleteId(null)
    } catch (err) {
      setError(err instanceof Error ? err.message : "Could not delete conversation.")
    } finally {
      setBusyId(null)
    }
  }

  return (
    <AppShell>
      <div className="mx-auto w-full max-w-2xl px-4 pt-5 md:px-6 md:pt-8">
        <header className="flex items-start justify-between gap-3">
          <div>
            <p className="text-[11px] font-semibold uppercase tracking-wider text-muted-foreground">
              Saved Conversations
            </p>
            <h1 className="mt-1 text-2xl font-extrabold tracking-tight text-foreground">History</h1>
            <p className="mt-1 text-xs text-muted-foreground">
              Reopen, continue, rename, or remove translation sessions.
            </p>
          </div>
          <Button
            onClick={() => navigate("/")}
            className="h-10 shrink-0 rounded-2xl bg-primary px-4 text-xs font-bold text-white shadow-sm hover:bg-primary/90"
          >
            <Plus className="mr-1.5 h-4 w-4" />
            New
          </Button>
        </header>

        <div className="mt-5 flex items-center gap-2">
          <div className="flex flex-1 items-center gap-2 rounded-2xl bg-white px-4 py-3 shadow-sm ring-1 ring-black/5">
            <Search className="h-4 w-4 text-muted-foreground" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Search conversations..."
              className="w-full bg-transparent text-sm text-foreground outline-none placeholder:text-muted-foreground"
            />
            {query && (
              <button onClick={() => setQuery("")} aria-label="Clear search">
                <X className="h-4 w-4 text-muted-foreground" />
              </button>
            )}
          </div>
          <button
            onClick={() => void fetchAll()}
            className="flex h-11 w-11 shrink-0 items-center justify-center rounded-2xl bg-white text-foreground shadow-sm ring-1 ring-black/5 hover:text-primary"
            aria-label="Refresh conversations"
          >
            <RefreshCw className={`h-4 w-4 ${loading ? "animate-spin" : ""}`} />
          </button>
        </div>

        {error && (
          <div className="mt-4 rounded-2xl bg-red-50 px-4 py-3 text-xs text-red-700 ring-1 ring-red-200">
            {error}
          </div>
        )}

        <div className="mt-5 space-y-3">
          {loading ? (
            <div className="flex items-center justify-center rounded-[24px] bg-white py-12 text-sm text-muted-foreground shadow-sm ring-1 ring-black/5">
              <Loader2 className="mr-2 h-4 w-4 animate-spin text-primary" />
              Loading conversations...
            </div>
          ) : filtered.length === 0 ? (
            <div className="rounded-[24px] bg-white px-5 py-12 text-center shadow-sm ring-1 ring-black/5">
              <MessageSquare className="mx-auto h-8 w-8 text-primary/60" />
              <p className="mt-3 text-sm font-bold text-foreground">
                {query.trim() ? "No matching conversations" : "No conversations yet"}
              </p>
              <p className="mt-1 text-xs text-muted-foreground">
                {query.trim()
                  ? "Try a different search term."
                  : "Start translating on Home and your conversations will be saved automatically."}
              </p>
              {!query.trim() && (
                <Button
                  onClick={() => navigate("/")}
                  className="mt-4 rounded-xl bg-primary text-xs font-semibold text-white hover:bg-primary/90"
                >
                  Start a conversation
                </Button>
              )}
            </div>
          ) : (
            filtered.map((item) => {
              const isRenaming = renamingId === item.id
              const isConfirmingDelete = confirmDeleteId === item.id
              const isBusy = busyId === item.id

              return (
                <div
                  key={item.id}
                  className="rounded-[24px] bg-white p-4 shadow-sm ring-1 ring-black/5 transition hover:ring-primary/25"
                >
                  {isRenaming ? (
                    <div className="flex items-center gap-2">
                      <input
                        value={renameDraft}
                        onChange={(e) => setRenameDraft(e.target.value)}
                        onKeyDown={(e) => {
                          if (e.key === "Enter") void commitRename(item.id)
                          if (e.key === "Escape") setRenamingId(null)
                        }}
                        autoFocus
                        maxLength={80}
                        className="min-w-0 flex-1 rounded-xl bg-background px-3 py-2 text-sm text-foreground outline-none ring-1 ring-primary/40"
                      />
                      <button
                        disabled={isBusy || !renameDraft.trim()}
                        onClick={() => void commitRename(item.id)}
                        className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-primary text-white disabled:opacity-50"
                        aria-label="Save title"
                      >
                        <Check className="h-4 w-4" />
                      </button>
                      <button
                        onClick={() => setRenamingId(null)}
                        className="inline-flex h-9 w-9 shrink-0 items-center justify-center rounded-full bg-background text-foreground ring-1 ring-black/10"
                        aria-label="Cancel rename"
                      >
                        <X className="h-4 w-4" />
                      </button>
                    </div>
                  ) : (
                    <div className="flex items-start justify-between gap-3">
                      <button
                        onClick={() => navigate(`/?conversation=${encodeURIComponent(item.id)}`)}
                        className="min-w-0 flex-1 text-left"
                      >
                        <p className="truncate text-sm font-bold text-foreground">{item.title}</p>
                        <p className="mt-1 text-xs text-muted-foreground">
                          {item.message_count} {item.message_count === 1 ? "message" : "messages"}
                          {item.updated_at ? ` · ${formatUpdated(item.updated_at)}` : ""}
                        </p>
                      </button>

                      <div className="flex shrink-0 items-center gap-1">
                        <button
                          onClick={() => startRename(item)}
                          disabled={isBusy}
                          className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-background text-muted-foreground hover:text-primary"
                          aria-label={`Rename ${item.title}`}
                        >
                          <Pencil className="h-3.5 w-3.5" />
                        </button>
                        <button
                          onClick={() => {
                            setRenamingId(null)
                            setConfirmDeleteId(isConfirmingDelete ? null : item.id)
                          }}
                          disabled={isBusy}
                          className="inline-flex h-8 w-8 items-center justify-center rounded-full bg-background text-muted-foreground hover:text-red-600"
                          aria-label={`Delete ${item.title}`}
                        >
                          <Trash2 className="h-3.5 w-3.5" />
                        </button>
                      </div>
                    </div>
                  )}

                  {isConfirmingDelete && (
                    <div className="mt-3 flex items-center justify-between gap-2 rounded-xl bg-red-50 px-3 py-2 text-xs text-red-700 ring-1 ring-red-200">
                      <span className="font-medium">Delete this conversation permanently?</span>
                      <div className="flex shrink-0 gap-1.5">
                        <button
                          disabled={isBusy}
                          onClick={() => void commitDelete(item.id)}
                          className="rounded-lg bg-red-600 px-2.5 py-1 font-semibold text-white disabled:opacity-50"
                        >
                          Delete
                        </button>
                        <button
                          onClick={() => setConfirmDeleteId(null)}
                          className="rounded-lg bg-white px-2.5 py-1 font-semibold text-foreground ring-1 ring-black/10"
                        >
                          Cancel
                        </button>
                      </div>
                    </div>
                  )}
                </div>
              )
            })
          )}
        </div>
      </div>
    </AppShell>
  )
}
