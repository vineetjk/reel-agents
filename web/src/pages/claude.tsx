import * as React from "react"
import { FlaskConicalIcon, TrashIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Skeleton } from "@/components/ui/skeleton"
import { Tabs, TabsContent, TabsList, TabsTrigger } from "@/components/ui/tabs"
import { Command, Field, PageHeader, SecretInput, Spinner, StatusIcon, Steps, fail } from "@/components/common"
import { api, type Check, type ClaudeState } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"

export function ClaudePage({ refresh }: { refresh: () => void }) {
  const sys = useApi<{ checks: Check[]; claude: ClaudeState }>("/api/system")
  const [token, setToken] = React.useState("")
  const { busy, run } = useAction()
  const c = sys.data?.claude
  const save = (e: React.FormEvent) => { e.preventDefault(); run("save", async () => {
    try { await api.put("/api/claude/token", { token }); setToken(""); toast.success("Token saved."); await sys.reload(); refresh() } catch (e) { fail(e) }
  }) }
  const forget = () => run("forget", async () => { try { await api.del("/api/claude/token"); toast.success("Token removed."); await sys.reload(); refresh() } catch (e) { fail(e) } })
  const test = () => run("test", async () => {
    try {
      const r = await api.post<{ ok: boolean; message: string }>("/api/claude/test")
      if (r.ok) toast.success("Claude answered. Everything works."); else toast.error(r.message)
      await sys.reload(); refresh()
    } catch (e) { fail(e) }
  })
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Claude Code" description="The agents on this machine write ideas, scripts and captions with Claude Code, using your Claude plan." />
      <Card>
        <CardHeader><CardTitle>Status</CardTitle></CardHeader>
        <CardContent>
          {!c ? <Skeleton className="h-16" /> : (
            <div className="grid gap-4 sm:grid-cols-3">
              <div className="flex items-start gap-3"><StatusIcon tone={c.installed ? "done" : "error"} /><div><div className="text-sm font-medium">Installed</div><div className="text-muted-foreground text-sm">{c.installed ? `Version ${c.version ?? "unknown"}` : "Not found"}</div></div></div>
              <div className="flex items-start gap-3"><StatusIcon tone={c.signed_in ? "done" : "todo"} /><div><div className="text-sm font-medium">Signed in</div><div className="text-muted-foreground text-sm">{c.signed_in ? (c.token_saved ? "With a saved token" : `Yes${c.method ? ` (${c.method})` : ""}`) : "Not yet"}</div></div></div>
              <div className="flex items-start gap-3"><StatusIcon tone={c.last_test ? (c.last_test.ok ? "done" : "error") : "todo"} /><div><div className="text-sm font-medium">Last test</div><div className="text-muted-foreground line-clamp-2 text-sm">{c.last_test ? c.last_test.message : "Not run yet"}</div></div></div>
            </div>
          )}
        </CardContent>
        <CardFooter className="border-t">
          <Button variant="outline" onClick={test} disabled={!!busy || !c?.installed}>{busy === "test" ? <Spinner /> : <FlaskConicalIcon />}{busy === "test" ? "Asking Claude…" : "Test Claude"}</Button>
          <span className="text-muted-foreground ml-3 hidden text-xs sm:inline">Sends one tiny question. It can take up to a minute.</span>
        </CardFooter>
      </Card>

      {c && !c.installed && (
        <Alert variant="warning"><AlertTitle>Install Claude Code first</AlertTitle><AlertDescription><p>Run this in a terminal on this machine, then press Check again on This machine.</p><Command className="mt-1 w-full">curl -fsSL https://claude.ai/install.sh | bash</Command></AlertDescription></Alert>
      )}

      <Card>
        <CardHeader>
          <CardTitle>Sign in</CardTitle>
          <CardDescription>Pick one. A token suits a Raspberry Pi or any machine without a screen.</CardDescription>
        </CardHeader>
        <CardContent>
          <Tabs defaultValue="token">
            <TabsList><TabsTrigger value="token">Paste a token <Badge variant="brand" className="ml-1 hidden sm:inline-flex">Recommended</Badge></TabsTrigger><TabsTrigger value="login">Sign in on this machine</TabsTrigger></TabsList>
            <TabsContent value="token" className="grid gap-5">
              <Steps>
                <li>On any computer where Claude Code is installed, run the command below and sign in with your Claude account.</li>
                <li>It prints a long token that starts with <code className="text-foreground">sk-ant-</code>. Paste it here. It stays on this machine only.</li>
              </Steps>
              <Command>claude setup-token</Command>
              <form onSubmit={save} className="grid gap-3">
                <Field label="Token" htmlFor="tok"><SecretInput id="tok" value={token} onChange={e => setToken(e.target.value)} saved={c?.token_saved} placeholder="sk-ant-…" /></Field>
                <div className="flex flex-wrap gap-2">
                  <Button type="submit" disabled={!token || !!busy}>{busy === "save" && <Spinner />}Save token</Button>
                  {c?.token_saved && <Button type="button" variant="ghost" onClick={forget} disabled={!!busy}><TrashIcon />Remove token</Button>}
                </div>
              </form>
            </TabsContent>
            <TabsContent value="login" className="grid gap-4">
              <Steps>
                <li>Open a terminal on this machine (on a Pi, over SSH works).</li>
                <li>Run the command below, choose your Claude plan and finish the sign-in in a browser.</li>
                <li>Come back here and press Test Claude.</li>
              </Steps>
              <Command>claude auth login</Command>
            </TabsContent>
          </Tabs>
        </CardContent>
      </Card>
    </div>
  )
}
