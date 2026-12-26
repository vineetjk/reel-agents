import { CircleAlertIcon, CircleCheckIcon, CircleDashedIcon, CircleStopIcon, ExternalLinkIcon, HandIcon, Loader2Icon, RotateCcwIcon, TrashIcon } from "lucide-react"
import { toast } from "sonner"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { PageHeader, Spinner, fail } from "@/components/common"
import { api, type MadeStep, type MadeVideo } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"
import { cn } from "@/lib/utils"

type Made = { videos: MadeVideo[]; voice_by: "cloud" | "pi" }

function StepIcon({ status }: { status: MadeStep["status"] }) {
  const c = "size-4 shrink-0"
  if (status === "done") return <CircleCheckIcon className={cn(c, "text-success")} aria-label="Done" />
  if (status === "now") return <Loader2Icon className={cn(c, "text-brand animate-spin")} aria-label="Working" />
  if (status === "you") return <HandIcon className={cn(c, "text-brand")} aria-label="Waiting for you" />
  if (status === "warn") return <CircleAlertIcon className={cn(c, "text-warning")} aria-label="Trying again" />
  if (status === "failed") return <CircleStopIcon className={cn(c, "text-destructive")} aria-label="Stopped" />
  return <CircleDashedIcon className={cn(c, "text-muted-foreground")} aria-label="Not yet" />
}

function badge(v: MadeVideo) {
  const cur = v.steps.find(s => s.status !== "done" && s.status !== "wait") ?? v.steps[v.steps.length - 1]
  if (v.state === "failed") return <Badge variant="destructive">Stopped at {cur.label.toLowerCase()}</Badge>
  if (v.state === "dropped") return <Badge variant="outline">Dropped</Badge>
  if (v.state === "posted") return <Badge variant="outline">Posted</Badge>
  if (cur.status === "warn") return <Badge variant="warning">Trying again</Badge>
  if (cur.status === "you") return <Badge variant="brand">Needs you</Badge>
  if (v.state === "ready") return <Badge variant="success">Ready to post</Badge>
  return <Badge variant="secondary"><Spinner className="size-3" />{cur.label}</Badge>
}

function VideoCard({ v, busy, act }: { v: MadeVideo; busy: string | null; act: (v: MadeVideo, what: "retry" | "drop") => void }) {
  const waiting = v.state !== "failed" && v.can_retry
  return (
    <Card>
      <CardHeader className="gap-1">
        <div className="flex flex-wrap items-start justify-between gap-2">
          <CardTitle className="text-base">#{v.id} {v.title}</CardTitle>
          {badge(v)}
        </div>
        <CardDescription>{v.page}{v.style ? ` · ${v.style}` : ""}</CardDescription>
      </CardHeader>
      <CardContent className="grid gap-4">
        <ol className="grid gap-2 text-sm">
          {v.steps.map(s => (
            <li key={s.label} className="flex items-start gap-2.5">
              <StepIcon status={s.status} />
              <span className={cn(s.status === "wait" && "text-muted-foreground")}>
                <span className="font-medium">{s.label}</span>{s.note && <span className="text-muted-foreground">: {s.note}</span>}
              </span>
            </li>
          ))}
        </ol>
        {v.error && <p className="bg-muted/60 rounded-md border px-3 py-2 font-mono text-xs break-words whitespace-pre-wrap">{v.error}</p>}
        {(v.session || v.can_retry || v.can_drop) && (
          <div className="flex flex-wrap gap-2">
            {v.can_retry && <Button size="sm" onClick={() => act(v, "retry")} disabled={!!busy}>{busy === `retry-${v.id}` ? <Spinner /> : <RotateCcwIcon />}{waiting ? "Try now" : "Try again"}</Button>}
            {v.session && <Button size="sm" variant="outline" asChild><a href={v.session} target="_blank" rel="noreferrer noopener"><ExternalLinkIcon />Claude's run</a></Button>}
            {v.can_drop && (
              <AlertDialog>
                <AlertDialogTrigger asChild><Button size="sm" variant="ghost" className="text-destructive hover:text-destructive" disabled={!!busy}>{busy === `drop-${v.id}` ? <Spinner /> : <TrashIcon />}Drop</Button></AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader><AlertDialogTitle>Drop #{v.id} {v.title}?</AlertDialogTitle><AlertDialogDescription>It won't be made or posted. Its idea stays in Telegram's history.</AlertDialogDescription></AlertDialogHeader>
                  <AlertDialogFooter><AlertDialogCancel>Cancel</AlertDialogCancel><AlertDialogAction onClick={() => act(v, "drop")}>Drop</AlertDialogAction></AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            )}
          </div>
        )}
      </CardContent>
    </Card>
  )
}

export function MakingPage() {
  const made = useApi<Made>("/api/making", 10000)
  const { busy, run } = useAction()
  const act = (v: MadeVideo, what: "retry" | "drop") => run(`${what}-${v.id}`, async () => {
    try { made.set({ ...made.data!, ...(await api.post<{ videos: MadeVideo[] }>(`/api/making/${v.id}/${what}`)) }); toast.success(what === "drop" ? "Dropped." : "Picking it up where it stopped.") } catch (e) { fail(e) }
  })
  const d = made.data
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Being made" description={<>Every video Claude makes, step by step. {d && (d.voice_by === "cloud" ? "Claude in the cloud records the voice and draws the video." : "This machine records the voice; Claude in the cloud draws the video.")} Try again picks up at the step that stopped and keeps the script and every voice line already made. Telegram shows the same steps: send /video and a number.</>} />
      {!d ? <Skeleton className="h-64" /> : !d.videos.length ? (
        <Card><CardContent className="text-muted-foreground py-10 text-center text-sm">Nothing is being made. Approve an idea in Telegram, or send /make and one line.</CardContent></Card>
      ) : (
        <div className="grid gap-4 lg:grid-cols-2">{d.videos.map(v => <VideoCard key={v.id} v={v} busy={busy} act={act} />)}</div>
      )}
    </div>
  )
}
