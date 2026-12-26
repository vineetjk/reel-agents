import { RefreshCwIcon } from "lucide-react"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Command, PageHeader, StatusIcon } from "@/components/common"
import { type Check, type ClaudeState, type Overview } from "@/lib/api"
import { useApi } from "@/lib/hooks"

export function MachinePage({ overview }: { overview: Overview | null }) {
  const sys = useApi<{ checks: Check[]; claude: ClaudeState }>("/api/system")
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="This machine" description="What reel-agents needs here. Missing tools come with the command that installs them; run it in a terminal on this machine, then check again."
        action={<Button variant="outline" onClick={sys.reload}><RefreshCwIcon />Check again</Button>} />
      <Card className="gap-0 py-0">
        {!sys.data ? <div className="grid gap-3 p-5">{[0, 1, 2, 3].map(i => <Skeleton key={i} className="h-10" />)}</div> : (
          <ul className="divide-y">
            {sys.data.checks.map(c => (
              <li key={c.id} className="flex gap-4 px-5 py-4">
                <StatusIcon tone={c.ok ? "done" : c.required ? "error" : "optional"} className="mt-0.5" />
                <div className="min-w-0 flex-1 space-y-2">
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="text-sm font-medium">{c.label}</span>
                    {!c.required && <Badge variant="secondary">Optional</Badge>}
                    <span className="text-muted-foreground ml-auto truncate font-mono text-xs">{c.detail}</span>
                  </div>
                  <p className="text-muted-foreground text-sm">{c.why}</p>
                  {c.fix && <Command>{c.fix}</Command>}
                </div>
              </li>
            ))}
          </ul>
        )}
      </Card>
      {overview && (
        <Card>
          <CardHeader><CardTitle>Where things are</CardTitle><CardDescription>Back up the data folder: it holds your settings, keys and videos.</CardDescription></CardHeader>
          <CardContent className="grid gap-4 text-sm sm:grid-cols-3">
            <div className="grid gap-1"><span className="text-muted-foreground">Data folder</span><code className="break-all">{overview.data_dir}</code></div>
            <div className="grid gap-1"><span className="text-muted-foreground">Version</span><span>{overview.version}{overview.system.frozen ? "" : " (from source)"}</span></div>
            <div className="grid gap-1"><span className="text-muted-foreground">System</span><span>{overview.system.os} · {overview.system.arch}</span></div>
          </CardContent>
        </Card>
      )}
    </div>
  )
}
