import * as React from "react"
import { PlusIcon, SaveIcon, TrashIcon, XIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle, DialogTrigger } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Textarea } from "@/components/ui/textarea"
import { Field, PageHeader, Spinner, fail } from "@/components/common"
import { api, type Mode, type Page, type Platform, type StyleLibrary } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"
import { cn } from "@/lib/utils"

const DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
const PLATFORMS: { id: Platform; label: string }[] = [{ id: "instagram", label: "Instagram" }, { id: "facebook", label: "Facebook" }, { id: "youtube", label: "YouTube" }]
const MODES: { id: Mode; label: string }[] = [{ id: "api", label: "Post automatically" }, { id: "manual", label: "Send to me to post" }, { id: "off", label: "Off" }]

function NewPage({ created }: { created: (p: Page) => void }) {
  const [open, setOpen] = React.useState(false)
  const [name, setName] = React.useState("")
  const [id, setId] = React.useState("")
  const [busy, setBusy] = React.useState(false)
  const auto = name.toLowerCase().normalize("NFKD").replace(/[^a-z0-9]+/g, "_").replace(/^_|_$/g, "").slice(0, 30)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setBusy(true)
    try { const p = await api.post<Page>("/api/pages", { id: id || auto, name }); toast.success(`Added ${p.name}.`); setOpen(false); setName(""); setId(""); created(p) } catch (e) { fail(e) } finally { setBusy(false) }
  }
  return (
    <Dialog open={open} onOpenChange={setOpen}>
      <DialogTrigger asChild><Button><PlusIcon />New page</Button></DialogTrigger>
      <DialogContent>
        <form onSubmit={submit} className="grid gap-5">
          <DialogHeader><DialogTitle>New page</DialogTitle><DialogDescription>It starts with the example page's settings and one narrator. Change the details and characters after.</DialogDescription></DialogHeader>
          <Field label="Name" htmlFor="np-name"><Input id="np-name" value={name} onChange={e => setName(e.target.value)} placeholder="Space facts" required /></Field>
          <Field label="Short id" htmlFor="np-id" hint="3 to 30 of a–z, 0–9 and _. Used in commands like /voice."><Input id="np-id" value={id || auto} onChange={e => setId(e.target.value)} className="font-mono" required pattern="[a-z0-9_]{3,30}" /></Field>
          <DialogFooter><Button type="submit" disabled={busy}>{busy && <Spinner />}Add page</Button></DialogFooter>
        </form>
      </DialogContent>
    </Dialog>
  )
}

function Editor({ page, styles, saved, removed }: { page: Page; styles: { id: string; name: string }[]; saved: (p: Page) => void; removed: () => void }) {
  const [p, setP] = React.useState<Page>(page)
  const [yaml, setYaml] = React.useState(page.yaml)
  const [time, setTime] = React.useState("")
  const { busy, run } = useAction()
  React.useEffect(() => { setP(page); setYaml(page.yaml) }, [page])
  const set = <K extends keyof Page>(k: K, v: Page[K]) => setP(x => ({ ...x, [k]: v }))
  const dirty = JSON.stringify({ ...p, yaml: "" }) !== JSON.stringify({ ...page, yaml: "" })
  const save = () => run("save", async () => {
    try { const r = await api.put<Page>(`/api/pages/${p.id}`, { ...p, hashtags: (p.hashtags ?? []).join(" ") }); saved(r); toast.success("Saved.") } catch (e) { fail(e) }
  })
  const saveYaml = () => run("yaml", async () => { try { const r = await api.put<Page>(`/api/pages/${p.id}/yaml`, { yaml }); saved(r); toast.success("Saved.") } catch (e) { fail(e) } })
  const remove = () => run("del", async () => { try { await api.del(`/api/pages/${p.id}`); toast.success(`Removed ${p.name}.`); removed() } catch (e) { fail(e) } })
  const addTime = () => {
    if (!/^([01]\d|2[0-3]):[0-5]\d$/.test(time)) return toast.error("Use a time like 19:00.")
    if (!p.schedule.times.includes(time)) set("schedule", { ...p.schedule, times: [...p.schedule.times, time].sort() }); setTime("")
  }
  const toggleDay = (d: string) => set("schedule", { ...p.schedule, days: p.schedule.days.includes(d) ? p.schedule.days.filter(x => x !== d) : DAYS.filter(x => x === d || p.schedule.days.includes(x)) })
  const fid = (k: string) => `${p.id}-${k}`
  return (
    <Card>
      <CardHeader>
        <CardTitle className="flex flex-wrap items-center gap-2">{page.name}{page.paused && <Badge variant="warning">Paused</Badge>}</CardTitle>
        <CardDescription className="font-mono">{page.id}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-5">
        {page.problems.length > 0 && <Alert variant="destructive"><AlertTitle>This page needs a fix</AlertTitle><AlertDescription>{page.problems.join("; ")}</AlertDescription></Alert>}
        <Tabs defaultValue="basics">
          <TabsList className="w-full sm:w-fit"><TabsTrigger value="basics">Basics</TabsTrigger><TabsTrigger value="cast">Characters</TabsTrigger><TabsTrigger value="schedule">Schedule</TabsTrigger><TabsTrigger value="posting">Posting</TabsTrigger><TabsTrigger value="yaml">Advanced</TabsTrigger></TabsList>
          <TabsContent value="basics" className="grid gap-5 pt-2 sm:grid-cols-2">
            <Field label="Name" htmlFor={fid("name")}><Input id={fid("name")} value={p.name} onChange={e => set("name", e.target.value)} /></Field>
            <Field label="Language" htmlFor={fid("lang")} hint="What the videos are spoken in."><Input id={fid("lang")} value={p.language} onChange={e => set("language", e.target.value)} /></Field>
            <Field label="What the page is about" htmlFor={fid("theme")} className="sm:col-span-2"><Textarea id={fid("theme")} value={p.theme} onChange={e => set("theme", e.target.value)} rows={3} /></Field>
            <Field label="Audience" htmlFor={fid("aud")}><Input id={fid("aud")} value={p.audience ?? ""} onChange={e => set("audience", e.target.value)} /></Field>
            <Field label="Tone" htmlFor={fid("tone")}><Input id={fid("tone")} value={p.tone ?? ""} onChange={e => set("tone", e.target.value)} /></Field>
            <div className="grid content-start gap-2">
              <Label htmlFor={fid("style")}>Default look</Label>
              <Select value={p.style || "cartoon3d"} onValueChange={v => set("style", v)}>
                <SelectTrigger id={fid("style")}><SelectValue /></SelectTrigger>
                <SelectContent>{styles.map(s => <SelectItem key={s.id} value={s.id}>{s.name}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <Field label="Video length (seconds)" htmlFor={fid("sec")} hint="10 to 85."><Input id={fid("sec")} type="number" min={10} max={85} value={p.seconds ?? 35} onChange={e => set("seconds", Number(e.target.value))} /></Field>
            <Field label="Topics" htmlFor={fid("topics")} hint="One per line. Ideas are looked for here." className="sm:col-span-1"><Textarea id={fid("topics")} value={(p.topics ?? []).join("\n")} onChange={e => set("topics", e.target.value.split("\n"))} rows={4} /></Field>
            <Field label="Keep away from" htmlFor={fid("avoid")} hint="One per line." className="sm:col-span-1"><Textarea id={fid("avoid")} value={(p.avoid ?? []).join("\n")} onChange={e => set("avoid", e.target.value.split("\n"))} rows={4} /></Field>
          </TabsContent>
          <TabsContent value="cast" className="grid gap-4 pt-2">
            <p className="text-muted-foreground text-sm">Who speaks in this page's videos. Every script is written for these characters only, so a sample character left here keeps showing up. One narrator is fine. Looks such as outfit and hair are under Advanced.</p>
            {Object.entries(p.cast ?? {}).map(([name, m], i) => (
              <div key={i} className="grid gap-3 rounded-lg border p-4 sm:grid-cols-[10rem_1fr_12rem_auto] sm:items-end">
                <Field label="Name" htmlFor={fid(`cn${i}`)} hint="a–z, 0–9, _"><Input id={fid(`cn${i}`)} value={name} className="font-mono" onChange={e => set("cast", Object.fromEntries(Object.entries(p.cast).map(([k, v]) => [k === name ? e.target.value.toLowerCase().replace(/[^a-z0-9_]/g, "_") : k, v])))} /></Field>
                <Field label="Who they are" htmlFor={fid(`ca${i}`)}><Input id={fid(`ca${i}`)} value={m.about ?? ""} placeholder="calm narrator who explains" onChange={e => set("cast", { ...p.cast, [name]: { ...m, about: e.target.value } })} /></Field>
                <Field label="ElevenLabs voice ID" htmlFor={fid(`cv${i}`)}><Input id={fid(`cv${i}`)} value={m.voice ?? ""} className="font-mono text-xs" onChange={e => set("cast", { ...p.cast, [name]: { ...m, voice: e.target.value } })} /></Field>
                <Button type="button" variant="ghost" size="icon" aria-label={`Remove ${name}`} disabled={Object.keys(p.cast).length < 2} onClick={() => set("cast", Object.fromEntries(Object.entries(p.cast).filter(([k]) => k !== name)))}><TrashIcon /></Button>
              </div>
            ))}
            <div><Button type="button" variant="outline" onClick={() => { let n = "narrator", k = 2; while (p.cast?.[n]) n = `speaker${k++}`; set("cast", { ...(p.cast ?? {}), [n]: { about: "", voice: "" } }) }}><PlusIcon />Add character</Button></div>
          </TabsContent>
          <TabsContent value="schedule" className="grid gap-6 pt-2">
            <div className="grid gap-3">
              <Label id={fid("days")}>Posting days</Label>
              <div className="flex flex-wrap gap-2" role="group" aria-labelledby={fid("days")}>
                {DAYS.map(d => {
                  const on = p.schedule.days.includes(d)
                  return <Button key={d} type="button" size="sm" variant={on ? "default" : "outline"} aria-pressed={on} onClick={() => toggleDay(d)} className="w-12 capitalize">{d}</Button>
                })}
              </div>
            </div>
            <div className="grid gap-3">
              <Label htmlFor={fid("time")}>Posting times</Label>
              <div className="flex flex-wrap gap-2">
                {p.schedule.times.map(t => (
                  <Badge key={t} variant="secondary" className="h-8 gap-1.5 pr-1 pl-2.5 text-sm tabular-nums">{t}
                    <button type="button" onClick={() => set("schedule", { ...p.schedule, times: p.schedule.times.filter(x => x !== t) })} className="hover:bg-background focus-visible:ring-ring/50 rounded p-0.5 outline-none focus-visible:ring-2" aria-label={`Remove ${t}`}><XIcon className="size-3.5" /></button>
                  </Badge>
                ))}
                {!p.schedule.times.length && <span className="text-muted-foreground text-sm">No times yet.</span>}
              </div>
              <div className="flex max-w-xs gap-2">
                <Input id={fid("time")} type="time" value={time} onChange={e => setTime(e.target.value)} onKeyDown={e => { if (e.key === "Enter") { e.preventDefault(); addTime() } }} />
                <Button type="button" variant="outline" onClick={addTime}><PlusIcon />Add</Button>
              </div>
            </div>
            <div className="flex items-center justify-between gap-4 rounded-lg border p-4">
              <div className="space-y-1"><Label htmlFor={fid("paused")}>Paused</Label><p className="text-muted-foreground text-sm">No new ideas or posts for this page until you turn this off.</p></div>
              <Switch id={fid("paused")} checked={!!p.paused} onCheckedChange={v => set("paused", v)} />
            </div>
          </TabsContent>
          <TabsContent value="posting" className="grid gap-5 pt-2">
            <div className="grid gap-3 sm:grid-cols-3">
              {PLATFORMS.map(pl => (
                <div key={pl.id} className="grid gap-2">
                  <Label htmlFor={fid(pl.id)}>{pl.label}</Label>
                  <Select value={p.platforms[pl.id] ?? "off"} onValueChange={v => set("platforms", { ...p.platforms, [pl.id]: v as Mode })}>
                    <SelectTrigger id={fid(pl.id)}><SelectValue /></SelectTrigger>
                    <SelectContent>{MODES.map(m => <SelectItem key={m.id} value={m.id}>{m.label}</SelectItem>)}</SelectContent>
                  </Select>
                  <p className="text-muted-foreground text-xs">{page.accounts[pl.id] ? `Connected: ${page.accounts[pl.id]}` : "Not connected yet"}</p>
                </div>
              ))}
            </div>
            <Field label="Hashtags" htmlFor={fid("tags")} hint="Separated by spaces. Added to every caption."><Input id={fid("tags")} value={(p.hashtags ?? []).join(" ")} onChange={e => set("hashtags", e.target.value.split(/\s+/).filter(Boolean))} /></Field>
            <Field label="Caption footer" htmlFor={fid("foot")}><Input id={fid("foot")} value={p.footer ?? ""} onChange={e => set("footer", e.target.value)} /></Field>
            <div className="grid gap-3 sm:grid-cols-2">
              <div className="flex items-center justify-between gap-4 rounded-lg border p-4">
                <div className="space-y-1"><Label htmlFor={fid("ai")}>Label as made with AI</Label><p className="text-muted-foreground text-sm">Shown on Instagram and in the caption.</p></div>
                <Switch id={fid("ai")} checked={p.ai_label ?? true} onCheckedChange={v => set("ai_label", v)} />
              </div>
              <div className="flex items-center justify-between gap-4 rounded-lg border p-4">
                <div className="space-y-1"><Label htmlFor={fid("kids")}>Made for kids (YouTube)</Label><p className="text-muted-foreground text-sm">A legal statement to YouTube. Check it is right for this page.</p></div>
                <Switch id={fid("kids")} checked={!!p.made_for_kids} onCheckedChange={v => set("made_for_kids", v)} />
              </div>
            </div>
          </TabsContent>
          <TabsContent value="yaml" className="grid gap-3 pt-2">
            <p className="text-muted-foreground text-sm">The whole page profile, including the cast and their looks. Changes here are checked before they are saved.</p>
            <Textarea aria-label="Page profile (YAML)" value={yaml} onChange={e => setYaml(e.target.value)} rows={18} spellCheck={false} className="max-h-[60vh] font-mono text-xs leading-relaxed [field-sizing:fixed]" />
            <div><Button variant="outline" onClick={saveYaml} disabled={!!busy || yaml === page.yaml}>{busy === "yaml" ? <Spinner /> : <SaveIcon />}Save profile</Button></div>
          </TabsContent>
        </Tabs>
      </CardContent>
      <CardFooter className="flex-wrap gap-2 border-t">
        <Button onClick={save} disabled={!dirty || !!busy}>{busy === "save" ? <Spinner /> : <SaveIcon />}Save changes</Button>
        {dirty && <Button variant="ghost" onClick={() => setP(page)}>Undo</Button>}
        <AlertDialog>
          <AlertDialogTrigger asChild><Button variant="ghost" className="text-destructive hover:text-destructive ml-auto"><TrashIcon />Remove page</Button></AlertDialogTrigger>
          <AlertDialogContent>
            <AlertDialogHeader><AlertDialogTitle>Remove {page.name}?</AlertDialogTitle><AlertDialogDescription>Its profile and its Instagram, Facebook and YouTube connections are removed from this machine. Posts already published stay online.</AlertDialogDescription></AlertDialogHeader>
            <AlertDialogFooter><AlertDialogCancel>Cancel</AlertDialogCancel><AlertDialogAction onClick={remove}>Remove</AlertDialogAction></AlertDialogFooter>
          </AlertDialogContent>
        </AlertDialog>
      </CardFooter>
    </Card>
  )
}

export function PagesPage({ refresh }: { refresh: () => void }) {
  const pages = useApi<Page[]>("/api/pages")
  const styles = useApi<StyleLibrary>("/api/styles")
  const [pick, setPick] = React.useState<string | null>(null)
  const current = pages.data?.find(x => x.id === pick) ?? pages.data?.[0]
  const update = (p: Page) => { pages.set(list => (list ?? []).map(x => x.id === p.id ? p : x)); refresh() }
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Pages" description="Each page is one Instagram, Facebook or YouTube account with its own theme, language, cast and posting times." action={<NewPage created={p => { pages.set(l => [...(l ?? []), p]); setPick(p.id); refresh() }} />} />
      {!pages.data ? <Skeleton className="h-96" /> : !pages.data.length ? (
        <Card><CardContent className="text-muted-foreground py-10 text-center text-sm">No pages yet. Add one to start.</CardContent></Card>
      ) : (
        <>
          {pages.data.length > 1 && (
            <div className="flex flex-wrap gap-2" role="group" aria-label="Choose a page">
              {pages.data.map(x => (
                <button key={x.id} type="button" aria-pressed={current?.id === x.id} onClick={() => setPick(x.id)}
                  className={cn("focus-visible:ring-ring/50 rounded-full border px-3.5 py-1.5 text-sm font-medium outline-none transition-colors focus-visible:ring-[3px]", current?.id === x.id ? "bg-primary text-primary-foreground border-primary" : "hover:bg-accent")}>{x.name}</button>
              ))}
            </div>
          )}
          {current && <Editor key={current.id} page={current} styles={styles.data?.styles ?? [{ id: "cartoon3d", name: "3D Cartoon" }]} saved={update} removed={() => { pages.reload(); setPick(null); refresh() }} />}
        </>
      )}
    </div>
  )
}
