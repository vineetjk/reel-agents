import * as React from "react"
import { CalendarClockIcon, CalendarXIcon, FilmIcon, TrashIcon, UploadIcon } from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { Field, PageHeader, Spinner, fail } from "@/components/common"
import { api, ApiError, type OwnVideo, type Page, type Platform } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"
import { cn } from "@/lib/utils"

const PLATFORMS: { id: Platform; label: string }[] = [{ id: "instagram", label: "Instagram" }, { id: "facebook", label: "Facebook" }, { id: "youtube", label: "YouTube" }]
type Upload = { key: string; name: string; done: number; error?: string }

function send(file: File, onProgress: (f: number) => void) {
  return new Promise<OwnVideo[]>((resolve, reject) => {
    const x = new XMLHttpRequest()
    x.upload.onprogress = e => e.lengthComputable && onProgress(e.loaded / e.total)
    x.onload = () => { let d: { error?: string; videos?: OwnVideo[] } = {}; try { d = JSON.parse(x.responseText) } catch { /* empty */ }; x.status === 200 ? resolve(d.videos ?? []) : reject(new ApiError(d.error || `Upload failed (${x.status})`, x.status)) }
    x.onerror = () => reject(new ApiError("The connection broke. Please try again.", 0))
    x.open("PUT", "/api/videos/upload"); x.setRequestHeader("X-Reel", "1"); x.setRequestHeader("X-Name", encodeURIComponent(file.name)); x.setRequestHeader("Content-Type", "application/octet-stream")
    x.send(file)
  })
}

function stateBadge(v: OwnVideo) {
  if (v.state === "intake") return <Badge variant="secondary"><Spinner className="size-3" />Checking the file</Badge>
  if (v.state === "failed") return <Badge variant="destructive">Couldn't use it</Badge>
  if (v.state === "ready") return <Badge variant="success">Scheduled · {v.when ?? "next free slot"}</Badge>
  if (v.state === "posting") return <Badge variant="brand">Posting now</Badge>
  if (v.state === "posted") return <Badge variant="outline">Posted</Badge>
  return <Badge variant="warning">Needs details</Badge>
}

function VideoCard({ v, pages, changed }: { v: OwnVideo; pages: Page[]; changed: (list: OwnVideo[]) => void }) {
  const page = pages.find(p => p.id === (v.page ?? (pages.length === 1 ? pages[0].id : "")))
  const onFor = (p?: Page) => PLATFORMS.filter(x => (p?.platforms[x.id] ?? "off") !== "off").map(x => x.id)
  const [f, setF] = React.useState({ page: page?.id ?? "", caption: v.caption, hashtags: v.hashtags.join(" "), platforms: v.platforms.length ? v.platforms : onFor(page), when: v.due_local, ai: v.ai })
  const [pick, setPick] = React.useState(!!v.due_local)
  const { busy, run } = useAction()
  const editable = v.state === "draft" || v.state === "ready"
  const body = () => ({ ...f, when: pick ? f.when : "" })
  const act = (name: string, fn: () => Promise<OwnVideo[]>, msg: string) => run(name, async () => { try { changed(await fn()); toast.success(msg) } catch (e) { fail(e) } })
  const save = () => act("save", () => api.put<OwnVideo[]>(`/api/videos/${v.id}`, body()), v.state === "ready" ? "Saved. Still scheduled." : "Saved.")
  const schedule = () => act("schedule", async () => { await api.put(`/api/videos/${v.id}`, body()); return api.post<OwnVideo[]>(`/api/videos/${v.id}/schedule`) }, "Scheduled.")
  const pageOn = onFor(pages.find(p => p.id === f.page))
  const id = (k: string) => `v${v.id}-${k}`
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="grid gap-0 sm:grid-cols-[180px_1fr]">
        <div className="bg-muted relative h-56 sm:h-auto sm:aspect-[9/16]">
          {v.still ? <img src={`/api/videos/${v.id}/still?${v.state}`} alt="" className="size-full object-cover" /> : <div className="text-muted-foreground flex size-full items-center justify-center"><FilmIcon className="size-8" /></div>}
          <span className="bg-background/85 absolute top-2 left-2 rounded-md px-1.5 py-0.5 font-mono text-xs font-semibold backdrop-blur">#{v.id}</span>
        </div>
        <div className="grid content-start gap-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">{v.title}</div>
              {v.info.seconds && <div className="text-muted-foreground text-xs">{v.info.seconds} s · {v.info.width}×{v.info.height}</div>}
            </div>
            {stateBadge(v)}
          </div>
          {v.state === "failed" && <p className="text-destructive text-sm">{v.error}</p>}
          {editable && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Page" htmlFor={id("page")}>
                  <Select value={f.page} onValueChange={x => setF({ ...f, page: x, platforms: onFor(pages.find(p => p.id === x)) })}>
                    <SelectTrigger id={id("page")}><SelectValue placeholder="Choose a page" /></SelectTrigger>
                    <SelectContent>{pages.map(p => <SelectItem key={p.id} value={p.id}>{p.name}</SelectItem>)}</SelectContent>
                  </Select>
                </Field>
                <div className="grid content-start gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <Label htmlFor={id("when")}>When</Label>
                    <div className="flex items-center gap-2"><Label htmlFor={id("pick")} className="text-muted-foreground text-xs font-normal">Pick a time</Label><Switch id={id("pick")} checked={pick} onCheckedChange={setPick} /></div>
                  </div>
                  {pick ? <Input id={id("when")} type="datetime-local" value={f.when} onChange={e => setF({ ...f, when: e.target.value })} />
                    : <div id={id("when")} className="text-muted-foreground flex h-9 items-center rounded-md border border-dashed px-3 text-sm">Next free slot{v.slot ? `: ${v.slot}` : ""}</div>}
                  {pick && <p className="text-muted-foreground text-xs">In your page's time zone.</p>}
                </div>
              </div>
              <Field label="Caption" htmlFor={id("cap")} hint="Posted exactly as you type it.">
                <Textarea id={id("cap")} rows={4} value={f.caption} onChange={e => setF({ ...f, caption: e.target.value })} placeholder="Your caption" />
              </Field>
              <Field label="Hashtags" htmlFor={id("tags")} hint="Separated by spaces. The page's own hashtags are added after these.">
                <Input id={id("tags")} value={f.hashtags} onChange={e => setF({ ...f, hashtags: e.target.value })} placeholder="#kannada #karnataka" />
              </Field>
              <div className="flex flex-wrap items-center gap-x-6 gap-y-3">
                <div className="flex flex-wrap gap-2" role="group" aria-label="Where to post">
                  {PLATFORMS.map(p => {
                    const allowed = pageOn.includes(p.id); const on = f.platforms.includes(p.id)
                    return (
                      <button key={p.id} type="button" disabled={!allowed} aria-pressed={on} onClick={() => setF({ ...f, platforms: on ? f.platforms.filter(x => x !== p.id) : [...f.platforms, p.id] })}
                        title={allowed ? undefined : "Turned off for this page"}
                        className={cn("focus-visible:ring-ring/50 h-8 rounded-md border px-3 text-sm font-medium outline-none transition-colors focus-visible:ring-[3px] disabled:opacity-40",
                          on && allowed ? "bg-primary text-primary-foreground border-transparent" : "hover:bg-accent")}>{p.label}</button>
                    )
                  })}
                </div>
                <div className="flex items-center gap-2"><Switch id={id("ai")} checked={f.ai} onCheckedChange={x => setF({ ...f, ai: x })} /><Label htmlFor={id("ai")}>AI label</Label></div>
              </div>
            </>
          )}
          <div className="flex flex-wrap gap-2">
            {v.state === "draft" && <Button onClick={schedule} disabled={!!busy || !f.page || !f.caption.trim() || (pick && !f.when)}>{busy === "schedule" ? <Spinner /> : <CalendarClockIcon />}Schedule</Button>}
            {editable && <Button variant={v.state === "draft" ? "outline" : "default"} onClick={save} disabled={!!busy}>{busy === "save" && <Spinner />}Save</Button>}
            {v.state === "ready" && <Button variant="outline" onClick={() => act("un", () => api.post<OwnVideo[]>(`/api/videos/${v.id}/unschedule`), "Unscheduled. It stays here as a draft.")} disabled={!!busy}><CalendarXIcon />Unschedule</Button>}
            {(editable || v.state === "failed") && <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={() => act("drop", () => api.del<OwnVideo[]>(`/api/videos/${v.id}`), "Dropped.")} disabled={!!busy}><TrashIcon />Drop</Button>}
          </div>
        </div>
      </div>
    </Card>
  )
}

export function SchedulePage() {
  const list = useApi<OwnVideo[]>("/api/videos")
  const pages = useApi<Page[]>("/api/pages")
  const [uploads, setUploads] = React.useState<Upload[]>([])
  const [drag, setDrag] = React.useState(false)
  const input = React.useRef<HTMLInputElement>(null)
  const checking = list.data?.some(v => v.state === "intake")
  React.useEffect(() => { if (!checking) return; const t = window.setInterval(list.reload, 2500); return () => window.clearInterval(t) }, [checking, list.reload])
  const add = async (files: FileList | File[]) => {
    for (const file of Array.from(files)) {
      const key = `${file.name}-${file.size}-${Date.now()}`
      setUploads(u => [...u, { key, name: file.name, done: 0 }])
      try { list.set(await send(file, d => setUploads(u => u.map(x => x.key === key ? { ...x, done: d } : x)))); setUploads(u => u.filter(x => x.key !== key)) }
      catch (e) { setUploads(u => u.map(x => x.key === key ? { ...x, error: (e as Error).message } : x)) }
    }
  }
  if (!list.data || !pages.data) return <Skeleton className="h-96" />
  const waiting = list.data.filter(v => ["intake", "draft", "failed"].includes(v.state))
  const booked = list.data.filter(v => !["intake", "draft", "failed"].includes(v.state))
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Schedule" description="Post videos you already have. Upload the original file, type the caption and hashtags exactly as they should appear, and pick a time or the page's next free slot." />
      <Card>
        <CardHeader><CardTitle>Add videos</CardTitle><CardDescription>The file goes to this machine as it is, up to 2 GB each. It's only converted if Instagram or YouTube would refuse it.</CardDescription></CardHeader>
        <CardContent className="grid gap-3">
          <button type="button" onClick={() => input.current?.click()} onDragOver={e => { e.preventDefault(); setDrag(true) }} onDragLeave={() => setDrag(false)}
            onDrop={e => { e.preventDefault(); setDrag(false); add(e.dataTransfer.files) }}
            className={cn("focus-visible:ring-ring/50 grid place-items-center gap-2 rounded-xl border-2 border-dashed p-8 text-center outline-none transition-colors focus-visible:ring-[3px]", drag ? "border-brand bg-brand-soft" : "hover:bg-accent/50")}>
            <UploadIcon className="text-muted-foreground size-7" />
            <span className="text-sm font-medium">Drop videos here, or choose files</span>
            <span className="text-muted-foreground text-xs">MP4, MOV, M4V, WebM or MKV. You can pick several at once.</span>
          </button>
          <input ref={input} type="file" accept="video/*,.mkv" multiple hidden onChange={e => { if (e.target.files) add(e.target.files); e.target.value = "" }} />
          {uploads.map(u => (
            <div key={u.key} className="grid gap-1.5 rounded-lg border p-3">
              <div className="flex items-center justify-between gap-2 text-sm"><span className="truncate">{u.name}</span><span className={cn("shrink-0 text-xs", u.error ? "text-destructive" : "text-muted-foreground")}>{u.error ?? `${Math.round(u.done * 100)}%`}</span></div>
              {!u.error && <div className="bg-muted h-1.5 overflow-hidden rounded-full"><div className="bg-brand h-full transition-[width]" style={{ width: `${u.done * 100}%` }} /></div>}
            </div>
          ))}
          <p className="text-muted-foreground text-xs">In Telegram you can also send a video as a file (📎 › File) with your caption, hashtags and a time. Telegram lets the bot fetch files up to 20 MB, so bigger ones go here.</p>
        </CardContent>
      </Card>
      {waiting.length > 0 && <div className="grid gap-3"><h2 className="text-lg font-semibold">Waiting for details ({waiting.length})</h2>{waiting.map(v => <VideoCard key={`${v.id}-${v.state}`} v={v} pages={pages.data!} changed={list.set} />)}</div>}
      <div className="grid gap-3">
        <h2 className="text-lg font-semibold">Scheduled and recent ({booked.length})</h2>
        {booked.length ? booked.map(v => <VideoCard key={`${v.id}-${v.state}`} v={v} pages={pages.data!} changed={list.set} />)
          : <p className="text-muted-foreground rounded-lg border border-dashed p-8 text-center text-sm">Nothing scheduled yet.</p>}
      </div>
    </div>
  )
}
