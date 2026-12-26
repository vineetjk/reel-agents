import * as React from "react"
import { PlusIcon, SendIcon, TrashIcon } from "lucide-react"
import { toast } from "sonner"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { PageHeader, Spinner, Steps, fail } from "@/components/common"
import { api, type StyleInfo, type StyleLibrary } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"

const AUTO = "__auto"
const PICTURE = { made: "From your video", reference: "Your references", sample: "Sample sketch" } as const

function StyleCard({ s, types, removed }: { s: StyleInfo; types: Record<string, string>; removed: (lib: StyleLibrary) => void }) {
  const { busy, run } = useAction()
  const remove = () => run("rm", async () => { try { removed(await api.del<StyleLibrary>(`/api/styles/${s.id}`)); toast.success(`${s.name} removed.`) } catch (e) { fail(e) } })
  return (
    <Card className="gap-0 overflow-hidden py-0">
      <div className="bg-muted relative aspect-[3/4]">
        <img src={`/api/styles/${s.id}/picture`} alt={`How ${s.name} looks`} loading="lazy" className="size-full object-cover" />
        <span className="bg-background/85 absolute top-2 left-2 rounded-md px-1.5 py-0.5 font-mono text-xs font-semibold backdrop-blur">{s.number}</span>
        {s.picture !== "sample" && <span className="bg-background/85 text-muted-foreground absolute right-2 bottom-2 rounded-md px-1.5 py-0.5 text-[11px] backdrop-blur">{PICTURE[s.picture]}</span>}
      </div>
      <div className="grid gap-2 p-3">
        <div className="flex items-start justify-between gap-2">
          <div className="text-sm leading-tight font-semibold">{s.name}</div>
          {s.own && <Badge variant="brand">Yours</Badge>}
        </div>
        <p className="text-muted-foreground line-clamp-3 text-xs leading-relaxed" title={s.guide}>{s.guide}</p>
        {s.kinds.length > 0 && <div className="flex flex-wrap gap-1">{s.kinds.map(k => <Badge key={k} variant="secondary">{types[k] ?? k}</Badge>)}</div>}
        {s.own && (
          <AlertDialog>
            <AlertDialogTrigger asChild><Button variant="ghost" size="sm" className="text-destructive hover:text-destructive -ml-2 w-fit" disabled={!!busy}>{busy ? <Spinner /> : <TrashIcon />}Remove</Button></AlertDialogTrigger>
            <AlertDialogContent>
              <AlertDialogHeader><AlertDialogTitle>Remove {s.name}?</AlertDialogTitle><AlertDialogDescription>Its references are deleted from this machine. Videos already made in it stay as they are.</AlertDialogDescription></AlertDialogHeader>
              <AlertDialogFooter><AlertDialogCancel>Keep it</AlertDialogCancel><AlertDialogAction onClick={remove}>Remove</AlertDialogAction></AlertDialogFooter>
            </AlertDialogContent>
          </AlertDialog>
        )}
      </div>
    </Card>
  )
}

export function StylesPage() {
  const lib = useApi<StyleLibrary>("/api/styles")
  const [show, setShow] = React.useState<"all" | "mine">("all")
  const [label, setLabel] = React.useState("")
  const { busy, run } = useAction()
  if (!lib.data) return <Skeleton className="h-96" />
  const { styles, types } = lib.data
  const labels = Object.fromEntries(types.map(t => [t.id, t.label]))
  const setType = (id: string, style: string) => run(`t-${id}`, async () => {
    try { lib.set(await api.put<StyleLibrary>(`/api/styles/types/${id}`, { style: style === AUTO ? null : style })); toast.success("Saved.") } catch (e) { fail(e) }
  })
  const addType = (e: React.FormEvent) => { e.preventDefault(); run("add", async () => { try { lib.set(await api.post<StyleLibrary>("/api/styles/types", { label })); setLabel(""); toast.success("Added.") } catch (e) { fail(e) } }) }
  const mine = styles.filter(s => s.own)
  const shown = show === "mine" ? mine : styles
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Styles" description="Every look a video can have. Set one for each kind of video, and Claude uses it whenever an idea is of that kind. Otherwise it picks the look that suits each story." />

      <Card>
        <CardHeader><CardTitle>Style for each kind of video</CardTitle><CardDescription>Your own pick in Telegram, like "2 in pixel art", still wins over these.</CardDescription></CardHeader>
        <CardContent className="grid gap-3">
          <div className="grid gap-x-6 gap-y-3 sm:grid-cols-2">
            {types.map(t => (
              <div key={t.id} className="flex items-center justify-between gap-3">
                <label htmlFor={`t-${t.id}`} className="min-w-0 truncate text-sm font-medium">{t.label}</label>
                <Select value={t.style ?? AUTO} onValueChange={v => setType(t.id, v)} disabled={!!busy}>
                  <SelectTrigger id={`t-${t.id}`} size="sm" className="w-48 shrink-0"><SelectValue /></SelectTrigger>
                  <SelectContent>
                    <SelectItem value={AUTO}>Claude picks</SelectItem>
                    {styles.map(s => <SelectItem key={s.id} value={s.id}>{s.number}. {s.name}{s.own ? " (yours)" : ""}</SelectItem>)}
                  </SelectContent>
                </Select>
              </div>
            ))}
          </div>
          <form onSubmit={addType} className="flex max-w-md gap-2 pt-2">
            <Input value={label} onChange={e => setLabel(e.target.value)} placeholder="Another kind, e.g. Song tributes" aria-label="New kind of video" />
            <Button type="submit" variant="outline" disabled={!label.trim() || !!busy}>{busy === "add" ? <Spinner /> : <PlusIcon />}Add</Button>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Teach a new style</CardTitle><CardDescription>Claude studies your examples and writes how to draw that look, then you save it under a name.</CardDescription></CardHeader>
        <CardContent>
          <Steps>
            <li>In Telegram, send <code className="text-foreground">/newstyle Devotional</code> (any name).</li>
            <li>Send 1 to 5 examples: videos, pictures or links. Videos and pictures work best, since Instagram often blocks reading reels from a link.</li>
            <li>Send <code className="text-foreground">/done</code>, look at what Claude saw, and tap <span className="text-foreground">Save</span>.</li>
          </Steps>
          <p className="text-muted-foreground mt-3 flex items-center gap-1.5 text-sm"><SendIcon className="size-3.5" />In Telegram, <code className="text-foreground">/styles</code> sends these pictures and <code className="text-foreground">/styles 12</code> shows one bigger.</p>
        </CardContent>
      </Card>

      <div className="flex flex-wrap items-center justify-between gap-3">
        <h2 className="text-lg font-semibold">{shown.length} styles</h2>
        <Tabs value={show} onValueChange={v => setShow(v as "all" | "mine")}>
          <TabsList><TabsTrigger value="all">All</TabsTrigger><TabsTrigger value="mine">Yours ({mine.length})</TabsTrigger></TabsList>
        </Tabs>
      </div>
      {shown.length === 0
        ? <p className="text-muted-foreground rounded-lg border border-dashed p-8 text-center text-sm">You haven't taught any styles yet. Send <code className="text-foreground">/newstyle</code> and a name to the bot.</p>
        : <div className="grid grid-cols-2 gap-4 sm:grid-cols-3 lg:grid-cols-4">{shown.map(s => <StyleCard key={s.id} s={s} types={labels} removed={lib.set} />)}</div>}
      <p className="text-muted-foreground text-xs">Sample sketches show the feel of a look. Once a video is made in a style, its tile shows a frame from that video instead.</p>
    </div>
  )
}
