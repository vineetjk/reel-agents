import * as React from "react"
import { ArrowUpCircleIcon, ExternalLinkIcon, RefreshCwIcon, XIcon } from "lucide-react"
import { toast } from "sonner"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Spinner, fail } from "@/components/common"
import { api, type UpdateState } from "@/lib/api"

/** Release notes come from GitHub as Markdown; this shows them as plain lines without the link syntax. */
export function plainNotes(md: string | null) {
  return (md ?? "").split("\n").map(l => l.replace(/\*\*|__|`/g, "").replace(/\[([^\]]+)\]\([^)]+\)/g, "$1").replace(/^#+\s*/, "").replace(/^[*-]\s+/, "• ").trim()).filter(Boolean).slice(0, 12)
}

/** Waits for the program to come back on the new version, then reloads the page. */
function waitForRestart(version: string) {
  const want = version.replace(/^v/, "")
  const poll = async () => {
    try { const s = await api.get<{ version: string }>("/api/session"); if (s.version === want) { window.location.reload(); return } } catch { /* restarting */ }
    window.setTimeout(poll, 2000)
  }
  window.setTimeout(poll, 3000)
}

export function useUpdate(state: UpdateState | undefined, refresh: () => void) {
  const [busy, setBusy] = React.useState(false)
  const [local, setLocal] = React.useState<UpdateState | null>(null)
  const s = local && state && local.checked && state.checked && local.checked > state.checked ? local : state
  React.useEffect(() => {
    if (!s?.busy) return
    const t = window.setInterval(async () => { try { setLocal(await api.get<UpdateState>("/api/update")) } catch { /* restarting */ } }, 1500)
    return () => window.clearInterval(t)
  }, [s?.busy])
  const start = async () => {
    if (!s?.latest) return
    setBusy(true)
    try { setLocal(await api.post<UpdateState>("/api/update/apply", { version: s.latest })); waitForRestart(s.latest) } catch (e) { fail(e); setBusy(false) }
  }
  const check = async () => {
    setBusy(true)
    try { const r = await api.post<UpdateState>("/api/update/check"); setLocal(r); refresh(); toast[r.error ? "error" : "success"](r.error ?? (r.newer ? `${r.latest} is available.` : "You have the newest version.")) } catch (e) { fail(e) } finally { setBusy(false) }
  }
  return { s, busy: busy || !!s?.busy, start, check, setLocal }
}

export function UpdateBanner({ state, refresh }: { state: UpdateState | undefined; refresh: () => void }) {
  const { s, busy, start } = useUpdate(state, refresh)
  const [hidden, setHidden] = React.useState(() => sessionStorage.getItem("update-hidden"))
  const [open, setOpen] = React.useState(false)
  if (!s?.newer || !s.latest || hidden === s.latest) return null
  const notes = plainNotes(s.notes)
  return (
    <div role="status" className="border-brand/30 bg-brand-soft mb-6 flex flex-col gap-3 rounded-xl border p-4 sm:flex-row sm:items-center">
      <ArrowUpCircleIcon className="text-brand size-6 shrink-0" aria-hidden />
      <div className="min-w-0 flex-1 space-y-0.5">
        <div className="text-sm font-semibold">Reel agents {s.latest} is out</div>
        <div className="text-muted-foreground text-sm">
          {s.busy ? <>{s.step ?? "Updating"}… The page reloads by itself when it's back.</>
            : s.failed ? <>The last try didn't work: {s.failed}</>
            : <>You have v{s.current}. {s.can_update ? "Your settings and videos stay as they are." : "This copy runs from a git checkout: update it with git pull."}</>}
        </div>
      </div>
      <div className="flex shrink-0 flex-wrap items-center gap-2">
        {notes.length > 0 && <Button variant="ghost" size="sm" onClick={() => setOpen(true)}>What's new</Button>}
        {s.can_update && <Button size="sm" onClick={() => setOpen(true)} disabled={busy}>{busy ? <Spinner /> : <ArrowUpCircleIcon />}{busy ? "Updating" : "Update now"}</Button>}
        {!busy && <Button variant="ghost" size="icon" className="size-8" onClick={() => { sessionStorage.setItem("update-hidden", s.latest!); setHidden(s.latest) }} aria-label="Hide until next time"><XIcon /></Button>}
      </div>
      <AlertDialog open={open} onOpenChange={setOpen}>
        <AlertDialogContent>
          <AlertDialogHeader>
            <AlertDialogTitle>Update to {s.latest}?</AlertDialogTitle>
            <AlertDialogDescription>It downloads the release for this machine, checks it, and restarts. The bot is away for about a minute. Settings, pages and videos stay as they are.</AlertDialogDescription>
          </AlertDialogHeader>
          {notes.length > 0 && <ul className="bg-muted/50 text-muted-foreground max-h-56 space-y-1 overflow-y-auto rounded-md p-3 text-sm">{notes.map((n, i) => <li key={i}>{n}</li>)}</ul>}
          {s.url && <a href={s.url} target="_blank" rel="noreferrer" className="text-brand inline-flex items-center gap-1 text-sm font-medium hover:underline">Release page on GitHub <ExternalLinkIcon className="size-3.5" /></a>}
          <AlertDialogFooter>
            <AlertDialogCancel>Not now</AlertDialogCancel>
            {s.can_update && <AlertDialogAction onClick={start} className="bg-primary text-primary-foreground hover:bg-primary/90"><RefreshCwIcon />Update and restart</AlertDialogAction>}
          </AlertDialogFooter>
        </AlertDialogContent>
      </AlertDialog>
    </div>
  )
}
