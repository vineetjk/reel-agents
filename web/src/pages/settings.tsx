import * as React from "react"
import { SaveIcon } from "lucide-react"
import { toast } from "sonner"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Switch } from "@/components/ui/switch"
import { Field, PageHeader, SecretInput, Spinner, fail } from "@/components/common"
import { useUpdate } from "@/components/update"
import { api, type Overview, type Settings, type UpdateState } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"
import { useTheme } from "@/lib/theme"

const MODELS = [{ id: "sonnet", label: "Sonnet (balanced, recommended)" }, { id: "opus", label: "Opus (most capable, uses your plan faster)" }, { id: "haiku", label: "Haiku (fastest)" }]

function ModelSelect({ id, value, onChange }: { id: string; value: string; onChange: (v: string) => void }) {
  const known = MODELS.some(m => m.id === value)
  return (
    <Select value={value} onValueChange={onChange}>
      <SelectTrigger id={id}><SelectValue /></SelectTrigger>
      <SelectContent>{!known && <SelectItem value={value}>{value}</SelectItem>}{MODELS.map(m => <SelectItem key={m.id} value={m.id}>{m.label}</SelectItem>)}</SelectContent>
    </Select>
  )
}

function UpdatesCard({ overview, refresh }: { overview: Overview | null; refresh: () => void }) {
  const { s, busy, check, setLocal } = useUpdate(overview?.update, refresh)
  const [token, setToken] = React.useState("")
  const [saving, setSaving] = React.useState(false)
  const saveToken = async (e: React.FormEvent) => {
    e.preventDefault(); setSaving(true)
    try { const r = await api.put<UpdateState>("/api/update/token", { token }); setLocal(r); setToken(""); refresh(); toast[r.error ? "error" : "success"](r.error ?? "Token saved.") } catch (e) { fail(e) } finally { setSaving(false) }
  }
  const forget = async () => { try { setLocal(await api.del<UpdateState>("/api/update/token")); refresh(); toast.success("Token removed.") } catch (e) { fail(e) } }
  const when = s?.checked ? new Date(s.checked * 1000).toLocaleString([], { dateStyle: "medium", timeStyle: "short" }) : "not yet"
  return (
    <Card>
      <CardHeader><CardTitle>Updates</CardTitle><CardDescription>This machine looks for a new release every 6 hours. When one is out, you get a message in Telegram and a banner here, and you choose when to update.</CardDescription></CardHeader>
      <CardContent className="grid gap-5">
        <div className="flex flex-wrap items-center justify-between gap-3 rounded-lg border p-4">
          <div className="space-y-1 text-sm">
            <div><span className="font-medium">v{s?.current ?? "…"}</span>{s?.newer ? <> · <span className="text-brand font-medium">{s.latest} is available</span></> : s?.latest ? " · newest" : ""}</div>
            <div className="text-muted-foreground text-xs">Last checked: {when}{s?.error ? ` · ${s.error}` : ""}</div>
          </div>
          <Button variant="outline" onClick={check} disabled={busy}>{busy ? <Spinner /> : null}Check now</Button>
        </div>
        <form onSubmit={saveToken} className="grid gap-3">
          <Field label="GitHub token" htmlFor="ght" hint="Needed while the repo is private. Make a fine-grained token at github.com › Settings › Developer settings, for this repo only, with Contents: Read-only. It stays on this machine.">
            <SecretInput id="ght" value={token} onChange={e => setToken(e.target.value)} saved={s?.token_saved} placeholder="github_pat_…" />
          </Field>
          <div className="flex flex-wrap gap-2">
            <Button type="submit" disabled={!token || saving}>{saving && <Spinner />}Save token</Button>
            {s?.token_saved && <Button type="button" variant="ghost" onClick={forget}>Remove</Button>}
          </div>
        </form>
      </CardContent>
    </Card>
  )
}

export function SettingsPage({ overview, refresh }: { overview: Overview | null; refresh: () => void }) {
  const s = useApi<Settings>("/api/settings")
  const [v, setV] = React.useState<Settings | null>(null)
  const [pw, setPw] = React.useState({ current: "", new: "" })
  const { busy, run } = useAction()
  const { theme, setTheme } = useTheme()
  React.useEffect(() => { if (s.data) setV(s.data) }, [s.data])
  if (!v) return <Skeleton className="h-96" />
  const set = (k: string, x: string | number | boolean | string[]) => setV({ ...v, [k]: x })
  const num = (k: string) => (e: React.ChangeEvent<HTMLInputElement>) => set(k, e.target.value === "" ? "" : Number(e.target.value))
  const quiet = (v.quiet_hours as string[]) ?? ["22:30", "07:30"]
  const dirty = JSON.stringify(v) !== JSON.stringify(s.data)
  const save = () => run("save", async () => {
    try { const r = await api.put<{ settings: Settings; restart: boolean }>("/api/settings", v); s.set(r.settings); toast.success(r.restart ? "Saved. Restart on the Overview screen to use the new port." : "Saved.") } catch (e) { fail(e) }
  })
  const changePw = (e: React.FormEvent) => { e.preventDefault(); run("pw", async () => {
    try { await api.post("/api/auth/password", pw); setPw({ current: "", new: "" }); toast.success("Password changed. Other devices are signed out.") } catch (e) { fail(e) }
  }) }
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Settings" description="These apply to every page." />
      <UpdatesCard overview={overview} refresh={refresh} />
      <Card>
        <CardHeader><CardTitle>General</CardTitle></CardHeader>
        <CardContent className="grid gap-5 sm:grid-cols-2">
          <Field label="Time zone" htmlFor="tz" hint="Posting times and quiet hours use this. Example: Asia/Kolkata."><Input id="tz" value={String(v.timezone)} onChange={e => set("timezone", e.target.value)} className="font-mono" /></Field>
          <div className="grid content-start gap-2">
            <Label id="qh">Quiet hours</Label>
            <div className="flex items-center gap-2" role="group" aria-labelledby="qh">
              <Input type="time" aria-label="Quiet from" value={quiet[0]} onChange={e => set("quiet_hours", [e.target.value, quiet[1]])} />
              <span className="text-muted-foreground text-sm">to</span>
              <Input type="time" aria-label="Quiet until" value={quiet[1]} onChange={e => set("quiet_hours", [quiet[0], e.target.value])} />
            </div>
            <p className="text-muted-foreground text-xs">No idea messages in this window.</p>
          </div>
          <Field label="Keep posted videos for (days)" htmlFor="kd"><Input id="kd" type="number" min={1} max={365} value={Number(v.keep_days)} onChange={num("keep_days")} /></Field>
          <div className="flex items-center justify-between gap-4 rounded-lg border p-4 sm:col-span-2">
            <div className="space-y-1"><Label htmlFor="as">Approve scripts too</Label><p className="text-muted-foreground text-sm">Also ask you to approve each script before it is voiced.</p></div>
            <Switch id="as" checked={!!v.approve_script} onCheckedChange={x => set("approve_script", x)} />
          </div>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Claude</CardTitle><CardDescription>Models used on this machine. Both use your Claude plan.</CardDescription></CardHeader>
        <CardContent className="grid gap-5 sm:grid-cols-2">
          <div className="grid content-start gap-2"><Label htmlFor="cm">Ideas, scripts and captions</Label><ModelSelect id="cm" value={String(v["claude.model"])} onChange={x => set("claude.model", x)} /></div>
          <div className="grid content-start gap-2"><Label htmlFor="am">Claude Code tasks (/claude)</Label><ModelSelect id="am" value={String(v["assistant.model"])} onChange={x => set("assistant.model", x)} /></div>
          <Field label="Folder Claude may change freely" htmlFor="ws"><Input id="ws" value={String(v["assistant.workspace"])} onChange={e => set("assistant.workspace", e.target.value)} className="font-mono" /></Field>
          <Field label="Longest task (minutes)" htmlFor="tm"><Input id="tm" type="number" min={5} max={600} value={Number(v["assistant.timeout_min"])} onChange={num("assistant.timeout_min")} /></Field>
        </CardContent>
      </Card>
      <Card>
        <CardHeader><CardTitle>Network</CardTitle><CardDescription>Ports on your home network. A change takes effect after a restart.</CardDescription></CardHeader>
        <CardContent className="grid gap-5 sm:grid-cols-2">
          <Field label="Setup page port" htmlFor="sp"><Input id="sp" type="number" min={1024} max={65535} value={Number(v.setup_port)} onChange={num("setup_port")} /></Field>
          <Field label="Big video upload page port" htmlFor="up"><Input id="up" type="number" min={1024} max={65535} value={Number(v.upload_port)} onChange={num("upload_port")} /></Field>
        </CardContent>
      </Card>
      <div className="grid items-start gap-6 md:grid-cols-2">
        <Card>
          <CardHeader><CardTitle>Password</CardTitle><CardDescription>For this setup page.</CardDescription></CardHeader>
          <CardContent>
            <form onSubmit={changePw} className="grid gap-4">
              <Field label="Current password" htmlFor="pc"><SecretInput id="pc" value={pw.current} onChange={e => setPw({ ...pw, current: e.target.value })} autoComplete="current-password" /></Field>
              <Field label="New password" htmlFor="pn" hint="At least 8 characters."><SecretInput id="pn" value={pw.new} onChange={e => setPw({ ...pw, new: e.target.value })} autoComplete="new-password" /></Field>
              <div><Button type="submit" variant="outline" disabled={!pw.current || pw.new.length < 8 || !!busy}>{busy === "pw" && <Spinner />}Change password</Button></div>
            </form>
          </CardContent>
        </Card>
        <Card>
          <CardHeader><CardTitle>Appearance</CardTitle><CardDescription>Saved in this browser.</CardDescription></CardHeader>
          <CardContent>
            <div className="grid content-start gap-2"><Label htmlFor="th">Theme</Label>
              <Select value={theme} onValueChange={x => setTheme(x as "light" | "dark" | "system")}>
                <SelectTrigger id="th" className="sm:w-60"><SelectValue /></SelectTrigger>
                <SelectContent><SelectItem value="system">Same as this device</SelectItem><SelectItem value="light">Light</SelectItem><SelectItem value="dark">Dark</SelectItem></SelectContent>
              </Select>
            </div>
          </CardContent>
        </Card>
      </div>
      {dirty && (
        <div className="bg-background/90 supports-[backdrop-filter]:bg-background/75 sticky bottom-4 z-30 flex flex-wrap items-center gap-3 rounded-xl border p-3 pl-4 shadow-lg backdrop-blur" role="region" aria-label="Unsaved settings">
          <span className="text-sm font-medium">You have unsaved changes</span>
          <div className="ml-auto flex gap-2">
            <Button variant="ghost" onClick={() => setV(s.data)}>Undo</Button>
            <Button onClick={save} disabled={!!busy}>{busy === "save" ? <Spinner /> : <SaveIcon />}Save settings</Button>
          </div>
        </div>
      )}
    </div>
  )
}
