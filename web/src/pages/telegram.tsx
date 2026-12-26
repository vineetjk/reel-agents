import * as React from "react"
import { CheckCircle2Icon, LinkIcon, SendIcon, UnlinkIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { AlertDialog, AlertDialogAction, AlertDialogCancel, AlertDialogContent, AlertDialogDescription, AlertDialogFooter, AlertDialogHeader, AlertDialogTitle, AlertDialogTrigger } from "@/components/ui/alert-dialog"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { CopyButton, Ext, Field, PageHeader, SecretInput, Spinner, Steps, fail } from "@/components/common"
import { api, type Overview } from "@/lib/api"
import { useAction } from "@/lib/hooks"

type Pair = { code: string | null; status: "idle" | "waiting" | "paired" | "expired"; until: number | null; bot: string | null; owner: string | null }

export function TelegramPage({ overview, refresh }: { overview: Overview | null; refresh: () => void }) {
  const [token, setToken] = React.useState("")
  const [pair, setPair] = React.useState<Pair | null>(null)
  const { busy, run } = useAction()
  const paired = overview?.steps.find(s => s.id === "telegram")?.done
  const hasBot = !!overview?.bot

  React.useEffect(() => {
    if (pair?.status !== "waiting") return
    const t = window.setInterval(async () => {
      const p = await api.get<Pair>("/api/telegram/pair").catch(() => null)
      if (p) { setPair(p); if (p.status === "paired") { toast.success("Telegram is paired. The agents are starting."); refresh() } }
    }, 2500)
    return () => window.clearInterval(t)
  }, [pair?.status, refresh])

  const save = (e: React.FormEvent) => { e.preventDefault(); run("save", async () => {
    try {
      const r = await api.put<{ bot: string; restarting: boolean }>("/api/telegram/token", { token }); setToken("")
      toast.success(`Found ${r.bot}.${r.restarting ? " Restarting with the new bot." : ""}`); refresh()
    } catch (e) { fail(e) }
  }) }
  const start = () => run("pair", async () => { try { setPair(await api.post<Pair>("/api/telegram/pair")) } catch (e) { fail(e) } })
  const disconnect = () => run("disc", async () => {
    try { const r = await api.post<{ restarting: boolean }>("/api/telegram/disconnect"); setPair(null); toast.success(r.restarting ? "Disconnected. Restarting." : "Disconnected."); window.setTimeout(refresh, r.restarting ? 4000 : 0) } catch (e) { fail(e) }
  })

  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Telegram" description="You talk to your agents through your own Telegram bot. It answers only you." />
      {paired && (
        <Alert variant="success">
          <CheckCircle2Icon />
          <AlertTitle>Paired with {overview?.bot}</AlertTitle>
          <AlertDescription>
            <p>It listens only to {overview?.owner ?? "you"}. Open the bot in Telegram and send <code>/help</code> to start.</p>
          </AlertDescription>
        </Alert>
      )}
      <Card>
        <CardHeader>
          <CardTitle>1. Bot token</CardTitle>
          <CardDescription>{hasBot ? <>Saved for <span className="text-foreground font-medium">{overview?.bot}</span>. Paste another token only to switch bots.</> : "Make a bot and paste its token."}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-5">
          {!hasBot && <Steps><li>In Telegram, open <Ext href="https://t.me/BotFather">@BotFather</Ext> and send <code className="text-foreground">/newbot</code>.</li><li>Pick a name and a username. BotFather replies with a token.</li></Steps>}
          <form onSubmit={save} className="grid gap-3">
            <Field label="Bot token" htmlFor="bt"><SecretInput id="bt" value={token} onChange={e => setToken(e.target.value)} saved={hasBot} placeholder="123456789:AA…" /></Field>
            <div><Button type="submit" disabled={!token || !!busy}>{busy === "save" && <Spinner />}Check and save</Button></div>
          </form>
        </CardContent>
      </Card>
      <Card className={!hasBot ? "opacity-60" : undefined} aria-disabled={!hasBot}>
        <CardHeader>
          <CardTitle>2. Pair with your Telegram account</CardTitle>
          <CardDescription>So the bot knows who you are and ignores everyone else.</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-4">
          {paired ? (
            <div className="flex flex-wrap items-center gap-3">
              <span className="text-sm">Paired with <span className="font-medium">{overview?.owner}</span>.</span>
              <AlertDialog>
                <AlertDialogTrigger asChild><Button variant="outline" disabled={!!busy}><UnlinkIcon />Disconnect</Button></AlertDialogTrigger>
                <AlertDialogContent>
                  <AlertDialogHeader><AlertDialogTitle>Disconnect Telegram?</AlertDialogTitle><AlertDialogDescription>The bot stops listening and the agents stop until you pair again. Scheduled videos are kept.</AlertDialogDescription></AlertDialogHeader>
                  <AlertDialogFooter><AlertDialogCancel>Cancel</AlertDialogCancel><AlertDialogAction onClick={disconnect}>Disconnect</AlertDialogAction></AlertDialogFooter>
                </AlertDialogContent>
              </AlertDialog>
            </div>
          ) : pair?.status === "waiting" && pair.code ? (
            <div className="grid gap-4">
              <p className="text-muted-foreground text-sm">Open {pair.bot ?? "your bot"} in Telegram, press Start if you see it, and send it this code:</p>
              <div className="bg-brand-soft flex items-center justify-between gap-3 rounded-lg border border-transparent px-5 py-4">
                <span className="text-brand font-mono text-3xl font-semibold tracking-[0.3em] tabular-nums">{pair.code}</span>
                <CopyButton text={pair.code} label="Copy code" />
              </div>
              <div className="text-muted-foreground flex items-center gap-2 text-sm" role="status"><Spinner />Waiting for your message. The code works for 10 minutes.</div>
              {pair.bot && <div><Button variant="outline" asChild><a href={`https://t.me/${pair.bot.replace("@", "")}`} target="_blank" rel="noreferrer noopener"><SendIcon />Open {pair.bot}</a></Button></div>}
            </div>
          ) : (
            <div className="grid gap-3">
              {pair?.status === "expired" && <p className="text-destructive text-sm">The code ran out. Make a new one.</p>}
              <div><Button onClick={start} disabled={!hasBot || !!busy}>{busy === "pair" ? <Spinner /> : <LinkIcon />}Get a pairing code</Button></div>
            </div>
          )}
        </CardContent>
      </Card>
    </div>
  )
}
