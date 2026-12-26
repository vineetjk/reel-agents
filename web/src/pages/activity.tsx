import { Card } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { PageHeader } from "@/components/common"
import { useApi } from "@/lib/hooks"

export function ActivityPage() {
  const logs = useApi<{ lines: { t: number; text: string }[] }>("/api/logs", 5000)
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Activity" description="What reel-agents did since it last started. Updates every few seconds. The full log is in journalctl -u reel-agents (Linux) or ~/Library/Logs/reel-agents.log (macOS)." />
      <Card className="py-0">
        {!logs.data ? <Skeleton className="m-4 h-64" /> : !logs.data.lines.length ? <p className="text-muted-foreground p-6 text-sm">Nothing yet.</p> : (
          <ol className="max-h-[70vh] divide-y overflow-y-auto font-mono text-xs" aria-live="polite">
            {[...logs.data.lines].reverse().map((l, i) => (
              <li key={i} className="flex gap-4 px-4 py-2.5">
                <time className="text-muted-foreground shrink-0 tabular-nums">{new Date(l.t * 1000).toLocaleTimeString()}</time>
                <span className="min-w-0 break-words whitespace-pre-wrap">{l.text}</span>
              </li>
            ))}
          </ol>
        )}
      </Card>
    </div>
  )
}
