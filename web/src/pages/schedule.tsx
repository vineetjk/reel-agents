import * as React from "react"
import { CalendarClockIcon, CalendarXIcon, CheckIcon, ExternalLinkIcon, FilmIcon, LayersIcon, PlayIcon, SparklesIcon, TrashIcon, UploadIcon } from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Textarea } from "@/components/ui/textarea"
import { Field, PageHeader, Spinner, fail } from "@/components/common"
import { api, ApiError, type OwnVideo, type Page, type Platform, type StyleVersion } from "@/lib/api"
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
  if (v.state === "ready") return <Badge variant="success">Scheduled · {v.when ?? (v.slot ? `next in line, ${v.slot}` : "next free slot")}</Badge>
  if (v.state === "posting") return <Badge variant="brand">Posting now</Badge>
  if (v.state === "posted") return <Badge variant="outline">Posted</Badge>
  if (v.state === "review") return <Badge variant="brand">Waiting for your OK</Badge>
  return <Badge variant="warning">Needs details</Badge>
}

function Player({ v }: { v: OwnVideo }) {
  // preload="none" keeps a long list light: only the poster loads until you press play
  const k = `${v.state}-${v.version}`  // a new picked version gets a fresh picture and file, not the browser's copy of the old one
  if (v.video) return <video controls playsInline preload="none" poster={v.still ? `/api/videos/${v.id}/still?${k}` : undefined} src={`/api/videos/${v.id}/video?v=${v.version}`} className="size-full bg-black object-contain" aria-label={`Video #${v.id}`} />
  if (v.still) return <img src={`/api/videos/${v.id}/still?${k}`} alt="" className="size-full object-cover" />
  return <div className="text-muted-foreground flex size-full items-center justify-center"><FilmIcon className="size-8" /></div>
}

// every look this video was made in; Use makes one the video that is posted (files on the machine, nothing made again)
function Versions({ v, busy, use }: { v: OwnVideo; busy: string | null; use: (n: number) => void }) {
  const [open, setOpen] = React.useState<StyleVersion | null>(null)
  const label = (x: StyleVersion) => x.style || "Same look"
  return (
    <div className="grid gap-2">
      <div className="flex items-center justify-between gap-2">
        <div className="flex items-center gap-1.5 text-xs font-medium"><LayersIcon className="text-muted-foreground size-3.5" />Versions ({v.versions.length})</div>
        <span className="text-muted-foreground text-xs">{v.can_pick ? "Switching uses the video already made. Nothing is made again." : "This one has gone out."}</span>
      </div>
      <div className="-mx-1 flex gap-2 overflow-x-auto px-1 pb-1" role="list" aria-label={`Versions of video #${v.id}`}>
        {v.versions.map(x => (
          <div key={x.n} role="listitem" className={cn("grid w-28 shrink-0 content-start gap-1.5 rounded-lg border p-1.5", x.current && "border-brand ring-brand/30 ring-2")}>
            <button type="button" onClick={() => setOpen(x)} className="focus-visible:ring-ring/50 group relative aspect-[9/16] overflow-hidden rounded-md bg-black outline-none focus-visible:ring-[3px]" aria-label={`Watch version ${x.n}, ${label(x)}`}>
              <img src={`/api/videos/${v.id}/versions/${x.n}/still`} alt="" className="size-full object-cover" loading="lazy" />
              <span className="absolute inset-0 grid place-items-center bg-black/0 transition-colors group-hover:bg-black/30"><PlayIcon className="size-6 text-white opacity-0 drop-shadow transition-opacity group-hover:opacity-100" /></span>
              <span className="bg-background/85 absolute top-1 left-1 rounded px-1 font-mono text-[10px] font-semibold">{x.n}</span>
            </button>
            <div className="min-w-0">
              <div className="truncate text-xs font-medium" title={label(x)}>{label(x)}</div>
              <div className="text-muted-foreground truncate text-[10px]" title={x.when}>{x.when}</div>
              {x.old_words && <div className="text-warning truncate text-[10px]" title="Made before the words changed: its voice says the old lines">Earlier words</div>}
            </div>
            {x.current ? <Badge variant="brand" className="justify-center"><CheckIcon />Goes out</Badge>
              : v.can_pick ? <Button size="sm" variant="outline" className="h-7 text-xs" disabled={!!busy} onClick={() => use(x.n)}>{busy === `use${x.n}` ? <Spinner /> : null}Use</Button> : null}
          </div>
        ))}
      </div>
      <Dialog open={!!open} onOpenChange={o => !o && setOpen(null)}>
        <DialogContent className="sm:max-w-sm">
          {open && <>
            <DialogHeader>
              <DialogTitle>Version {open.n}: {label(open)}</DialogTitle>
              <DialogDescription>Made {open.when}.{open.old_words ? " It was made before the words changed, so its voice says the old lines." : ""}</DialogDescription>
            </DialogHeader>
            <div className="mx-auto aspect-[9/16] max-h-[60vh] overflow-hidden rounded-lg bg-black">
              <video controls playsInline autoPlay src={`/api/videos/${v.id}/versions/${open.n}/video`} poster={`/api/videos/${v.id}/versions/${open.n}/still`} className="size-full object-contain" aria-label={`Version ${open.n}`} />
            </div>
            <DialogFooter>
              {open.current ? <Badge variant="brand"><CheckIcon />This is the one that goes out</Badge>
                : v.can_pick && <Button disabled={!!busy} onClick={() => { use(open.n); setOpen(null) }}><CheckIcon />Use this one</Button>}
            </DialogFooter>
          </>}
        </DialogContent>
      </Dialog>
    </div>
  )
}

const NAMES: Record<string, string> = { instagram: "Instagram", facebook: "Facebook", youtube: "YouTube" }
function postState(s: string) { return s === "sent" ? "posted" : s === "manual" ? "yours to post" : s === "failed" ? "couldn't post" : s === "skipped" ? "left out" : s === "unsure" ? "not sure it went" : "posting" }

function VideoCard({ v, pages, changed }: { v: OwnVideo; pages: Page[]; changed: (list: OwnVideo[]) => void }) {
  const page = pages.find(p => p.id === (v.page ?? (pages.length === 1 ? pages[0].id : "")))
  const onFor = (p?: Page) => PLATFORMS.filter(x => (p?.platforms[x.id] ?? "off") !== "off").map(x => x.id)
  const [f, setF] = React.useState({ page: page?.id ?? "", title: v.post_title, caption: v.caption, hashtags: v.hashtags.join(" "), platforms: v.platforms.length ? v.platforms : onFor(page), when: v.due_local, ai: v.ai })
  const [pick, setPick] = React.useState(!!v.due_local)
  const { busy, run } = useAction()
  const editable = v.state === "draft" || v.state === "review" || v.state === "ready"
  const waiting = v.state === "draft" || v.state === "review"
  const body = () => ({ ...f, when: pick ? f.when : "" })
  const act = (name: string, fn: () => Promise<OwnVideo[]>, msg: string) => run(name, async () => { try { changed(await fn()); toast.success(msg) } catch (e) { fail(e) } })
  const save = () => act("save", () => api.put<OwnVideo[]>(`/api/videos/${v.id}`, body()), v.state === "ready" ? "Saved. Still scheduled." : "Saved.")
  const schedule = () => act("schedule", async () => { await api.put(`/api/videos/${v.id}`, body()); return api.post<OwnVideo[]>(`/api/videos/${v.id}/schedule`) }, "Scheduled.")
  const pageOn = onFor(pages.find(p => p.id === f.page))
  const id = (k: string) => `v${v.id}-${k}`
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="grid gap-0 sm:grid-cols-[180px_1fr]">
        <div className="bg-muted relative mx-auto aspect-[9/16] w-full max-w-[260px] sm:max-w-none">
          <Player v={v} />
          <span className="bg-background/85 pointer-events-none absolute top-2 left-2 rounded-md px-1.5 py-0.5 font-mono text-xs font-semibold backdrop-blur">#{v.id}</span>
        </div>
        <div className="grid content-start gap-4 p-4">
          <div className="flex flex-wrap items-center justify-between gap-2">
            <div className="min-w-0">
              <div className="truncate text-sm font-semibold">{v.title}</div>
              <div className="text-muted-foreground flex flex-wrap items-center gap-x-2 text-xs">
                {v.made ? <span className="inline-flex items-center gap-1"><SparklesIcon className="size-3" />Made by Claude{v.style ? ` · ${v.style}` : ""}</span> : <span>Your video</span>}
                {!!v.info.seconds && <span>· {v.info.seconds} s · {v.info.width}×{v.info.height}</span>}
              </div>
            </div>
            {stateBadge(v)}
          </div>
          {v.state === "failed" && <p className="text-destructive text-sm">{v.error}</p>}
          {v.versions.length > 1 && <Versions v={v} busy={busy} use={n => act(`use${n}`, () => api.post<OwnVideo[]>(`/api/videos/${v.id}/version`, { n }), `Version ${n} is the one that goes out now.`)} />}
          {!editable && v.preview && (
            <div className="grid gap-1.5">
              <div className="text-muted-foreground text-xs font-medium">Caption</div>
              <p className="bg-muted/50 rounded-md border p-3 text-sm whitespace-pre-wrap">{v.preview}</p>
            </div>
          )}
          {v.posts.length > 0 && (
            <div className="flex flex-wrap gap-2">
              {v.posts.map(p => p.url
                ? <a key={p.platform} href={p.url} target="_blank" rel="noreferrer" className="hover:bg-accent inline-flex h-7 items-center gap-1 rounded-md border px-2 text-xs font-medium">{NAMES[p.platform]}: {postState(p.status)}<ExternalLinkIcon className="size-3" /></a>
                : <span key={p.platform} className="inline-flex h-7 items-center rounded-md border px-2 text-xs">{NAMES[p.platform]}: {postState(p.status)}</span>)}
            </div>
          )}
          {editable && (
            <>
              <div className="grid gap-4 sm:grid-cols-2">
                <Field label="Page" htmlFor={id("page")}>
                  <Select value={f.page} disabled={v.made} onValueChange={x => setF({ ...f, page: x, platforms: onFor(pages.find(p => p.id === x)) })}>
                    <SelectTrigger id={id("page")}><SelectValue placeholder="Choose a page" /></SelectTrigger>
                    <SelectContent>{pages.map(p => <SelectItem key={p.id} value={p.id}>{p.name}</SelectItem>)}</SelectContent>
                  </Select>
                  {v.made && <p className="text-muted-foreground text-xs">Claude made it for this page.</p>}
                </Field>
                <div className="grid content-start gap-2">
                  <div className="flex items-center justify-between gap-2">
                    <Label htmlFor={id("when")}>When</Label>
                    <div className="flex items-center gap-2"><Label htmlFor={id("pick")} className="text-muted-foreground text-xs font-normal">Pick a time</Label><Switch id={id("pick")} checked={pick} onCheckedChange={setPick} /></div>
                  </div>
                  {pick ? <Input id={id("when")} type="datetime-local" value={f.when} onChange={e => setF({ ...f, when: e.target.value })} />
                    : <div id={id("when")} className="text-muted-foreground flex h-9 items-center rounded-md border border-dashed px-3 text-sm">{v.made ? "Next posting time" : "Next free slot"}{v.slot ? `: ${v.slot}` : ""}</div>}
                  {pick && <p className="text-muted-foreground text-xs">In your page's time zone.</p>}
                </div>
              </div>
              <Field label="Title" htmlFor={id("title")} hint={`YouTube shows it above the video, and Facebook uses it too. ${100 - f.title.length} characters left.`}>
                <Input id={id("title")} maxLength={100} value={f.title} onChange={e => setF({ ...f, title: e.target.value })} placeholder="What the video is about" />
              </Field>
              <Field label="Caption" htmlFor={id("cap")} hint={v.made ? "Claude wrote this. It's posted exactly as it reads here, so edit it freely." : "Posted exactly as you type it."}>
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
            {waiting && <Button onClick={schedule} disabled={!!busy || !f.page || !f.title.trim() || !f.caption.trim() || (pick && !f.when)}>{busy === "schedule" ? <Spinner /> : <CalendarClockIcon />}Schedule</Button>}
            {editable && <Button variant={waiting ? "outline" : "default"} onClick={save} disabled={!!busy || !f.title.trim()}>{busy === "save" && <Spinner />}Save</Button>}
            {v.state === "ready" && <Button variant="outline" onClick={() => act("un", () => api.post<OwnVideo[]>(`/api/videos/${v.id}/unschedule`), v.made ? "Unscheduled. It waits for your OK again." : "Unscheduled. It stays here as a draft.")} disabled={!!busy}><CalendarXIcon />Unschedule</Button>}
            {(editable || v.state === "failed") && <Button variant="ghost" className="text-destructive hover:text-destructive" onClick={() => act("drop", () => api.del<OwnVideo[]>(`/api/videos/${v.id}`), "Dropped.")} disabled={!!busy}><TrashIcon />Drop</Button>}
          </div>
        </div>
      </div>
    </Card>
  )
}

// a change made in Telegram (new time or caption) gives the card fresh fields
const cardKey = (v: OwnVideo) => `${v.id}-${v.state}-${v.version}-${v.due ?? ""}-${v.post_title}-${v.caption}-${v.hashtags.join(" ")}`

export function SchedulePage() {
  const list = useApi<OwnVideo[]>("/api/videos", 30000)  // picks up videos scheduled in Telegram while the page is open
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
  const waiting = list.data.filter(v => ["intake", "draft", "review", "failed"].includes(v.state))
  const booked = list.data.filter(v => !["intake", "draft", "review", "failed"].includes(v.state))
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Schedule" description="Every video that's going out: the ones Claude made and you approved, in Telegram or here, and your own uploads. Play each one, change its caption, hashtags or time, and the bot sees the same change." />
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
      {waiting.length > 0 && <div className="grid gap-3"><h2 className="text-lg font-semibold">Waiting for you ({waiting.length})</h2>{waiting.map(v => <VideoCard key={cardKey(v)} v={v} pages={pages.data!} changed={list.set} />)}</div>}
      <div className="grid gap-3">
        <h2 className="text-lg font-semibold">Scheduled and recent ({booked.length})</h2>
        {booked.length ? booked.map(v => <VideoCard key={cardKey(v)} v={v} pages={pages.data!} changed={list.set} />)
          : <p className="text-muted-foreground rounded-lg border border-dashed p-8 text-center text-sm">Nothing scheduled yet.</p>}
      </div>
    </div>
  )
}
