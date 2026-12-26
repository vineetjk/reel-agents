import { ArrowRightIcon, RotateCwIcon } from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardAction, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { CopyButton, PageHeader, Spinner, StatusIcon, fail } from "@/components/common"
import { NAV } from "@/components/shell"
import { api, type Overview } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"

const WHAT: Record<string, string> = {
  system: "ffmpeg and the other tools this machine needs",
  claude: "Claude Code installed and signed in to your Claude plan",
  telegram: "Your bot, paired so it only listens to you",
  pages: "At least one page with a name, language and posting times",
  accounts: "Post automatically. Without it the bot sends you each video to post yourself",
  studio: "Only for having videos made: ElevenLabs voice and Claude in the cloud",
}

export function OverviewPage({ overview, refresh }: { overview: Overview | null; refresh: () => void }) {
  const { busy, run } = useAction()
  const logs = useApi<{ lines: { t: number; text: string }[] }>("/api/logs", 10000)
  if (!overview) return <div className="grid gap-4"><Skeleton className="h-10 w-64" /><Skeleton className="h-48" /><Skeleton className="h-64" /></div>
  const need = overview.steps.filter(s => !s.optional)
  const done = need.filter(s => s.done).length
  const restart = () => run("restart", async () => {
    try { await api.post("/api/agents/restart"); toast.success("Restarting. This page reconnects in a few seconds."); window.setTimeout(refresh, 4000) } catch (e) { fail(e) }
  })
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Overview" description="Set up each part once. After that you run everything from Telegram, and this page is only for changes." />
      <div className="grid gap-4 md:grid-cols-3">
        <Card className="md:col-span-2">
          <CardHeader>
            <CardDescription>Setup</CardDescription>
            <CardTitle className="text-3xl tabular-nums">{done} of {need.length} <span className="text-muted-foreground text-base font-normal">required steps done</span></CardTitle>
          </CardHeader>
          <CardContent>
            <div className="bg-muted h-2 overflow-hidden rounded-full" role="progressbar" aria-valuemin={0} aria-valuemax={need.length} aria-valuenow={done} aria-label="Setup progress">
              <div className="bg-brand h-full rounded-full transition-all" style={{ width: `${(done / need.length) * 100}%` }} />
            </div>
          </CardContent>
        </Card>
        <Card>
          <CardHeader>
            <CardDescription>Agents</CardDescription>
            <CardTitle className="flex items-center gap-2 text-xl">
              <span className={`size-2.5 rounded-full ${overview.agents.running ? "bg-success" : "bg-muted-foreground/50"}`} aria-hidden />
              {overview.agents.running ? "Running" : "Waiting for setup"}
            </CardTitle>
            <CardAction>
              <Button variant="outline" size="icon" className="size-8" onClick={restart} disabled={!!busy} aria-label="Restart reel-agents" title="Restart">{busy ? <Spinner /> : <RotateCwIcon />}</Button>
            </CardAction>
          </CardHeader>
          <CardContent className="text-muted-foreground text-sm leading-relaxed">
            {overview.agents.running ? <>The bot{overview.bot ? <> <span className="text-foreground font-medium">{overview.bot}</span></> : null} is listening{overview.owner ? <> to {overview.owner}</> : null}.</> : "They start by themselves once Telegram is paired."}
          </CardContent>
        </Card>
      </div>

      <Card className="gap-0 py-0">
        <ul className="divide-y">
          {overview.steps.map(s => {
            const nav = NAV.find(n => n.step === s.id)!
            return (
              <li key={s.id}>
                <a href={`#/${nav.path}`} className="hover:bg-accent/50 focus-visible:ring-ring/50 group flex items-center gap-4 px-5 py-4 outline-none focus-visible:ring-[3px] focus-visible:ring-inset first:rounded-t-xl last:rounded-b-xl">
                  <StatusIcon tone={s.done ? "done" : s.optional ? "optional" : "todo"} />
                  <div className="min-w-0 flex-1">
                    <div className="flex flex-wrap items-center gap-2 text-sm font-medium">{s.title}{s.optional && <Badge variant="secondary">Optional</Badge>}</div>
                    <p className="text-muted-foreground mt-0.5 text-sm">{WHAT[s.id]}</p>
                  </div>
                  <ArrowRightIcon className="text-muted-foreground size-4 shrink-0 transition-transform group-hover:translate-x-0.5" aria-hidden />
                </a>
              </li>
            )
          })}
        </ul>
      </Card>

      <div className="grid gap-4 md:grid-cols-2">
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Open this page from another device</CardTitle>
            <CardDescription>Any phone or computer on the same Wi-Fi.</CardDescription>
          </CardHeader>
          <CardContent className="grid gap-1.5">
            {overview.addresses.map(a => (
              <div key={a} className="bg-muted/60 flex items-center gap-2 rounded-md border py-1 pr-1 pl-3">
                <code className="min-w-0 flex-1 truncate text-[13px]">{a}</code><CopyButton text={a} />
              </div>
            ))}
          </CardContent>
        </Card>
        <Card className="min-w-0">
          <CardHeader>
            <CardTitle>Recent activity</CardTitle>
            <CardAction><Button variant="link" size="sm" className="h-auto px-0" asChild><a href="#/activity">All</a></Button></CardAction>
          </CardHeader>
          <CardContent>
            {logs.data?.lines.length ? (
              <ul className="grid min-w-0 gap-1.5 overflow-hidden font-mono text-xs">
                {logs.data.lines.slice(-6).reverse().map((l, i) => (
                  <li key={i} className="flex min-w-0 gap-3" title={l.text}><span className="text-muted-foreground shrink-0 tabular-nums">{new Date(l.t * 1000).toLocaleTimeString([], { hour: "2-digit", minute: "2-digit" })}</span><span className="min-w-0 truncate">{l.text}</span></li>
                ))}
              </ul>
            ) : <p className="text-muted-foreground text-sm">Nothing yet.</p>}
          </CardContent>
        </Card>
      </div>
    </div>
  )
}
