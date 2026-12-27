import * as React from "react"
import { FlaskConicalIcon, KeyRoundIcon, TrashIcon } from "lucide-react"
import { toast } from "sonner"
import { Alert, AlertDescription, AlertTitle } from "@/components/ui/alert"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardFooter, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Switch } from "@/components/ui/switch"
import { Skeleton } from "@/components/ui/skeleton"
import { Command, Ext, Field, PageHeader, SecretInput, Spinner, StatusIcon, Steps, fail } from "@/components/common"
import { api, type Studio } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"

export function StudioPage({ refresh }: { refresh: () => void }) {
  const st = useApi<Studio>("/api/studio")
  const [f, setF] = React.useState({ voice_by: "", elevenlabs: "", cloud_url: "", cloud_token: "", repo: "", branch: "", git_name: "", git_email: "" })
  const [checks, setChecks] = React.useState<{ id: string; ok: boolean; message: string }[] | null>(null)
  const { busy, run } = useAction()
  React.useEffect(() => { if (st.data) setF(x => ({ ...x, cloud_url: st.data!.cloud_url, repo: st.data!.repo, branch: st.data!.branch, git_name: st.data!.git_name, git_email: st.data!.git_email })) }, [st.data])
  const put = (name: string, body: Partial<typeof f> & { sound_music?: string; sound_effects?: boolean }, msg: string) => run(name, async () => {
    try { st.set(await api.put<Studio>("/api/studio", body)); setF(x => ({ ...x, elevenlabs: "", cloud_token: "" })); toast.success(msg); refresh() } catch (e) { fail(e) }
  })
  const forget = (what: "elevenlabs" | "cloud") => run(`forget-${what}`, async () => { try { st.set(await api.del<Studio>(`/api/studio/${what}`)); toast.success("Removed."); refresh() } catch (e) { fail(e) } })
  const key = () => run("key", async () => { try { st.set(await api.post<Studio>("/api/studio/deploy-key")); toast.success("Deploy key made.") } catch (e) { fail(e) } })
  const check = () => run("check", async () => { try { setChecks((await api.post<{ checks: { id: string; ok: boolean; message: string }[] }>("/api/studio/check")).checks) } catch (e) { fail(e) } })
  if (!st.data) return <Skeleton className="h-96" />
  const s = st.data
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Video studio" description="Optional. Only needed if the agents should make videos for you: Claude in the cloud records the voice with ElevenLabs, then draws and renders. Scheduling your own videos works without any of this."
        action={s.ready ? <Badge variant="success" className="h-7 px-2.5">Ready</Badge> : <Badge variant="secondary" className="h-7 px-2.5">Not set up</Badge>} />

      <Card>
        <CardHeader><CardTitle>ElevenLabs voice</CardTitle><CardDescription>Use a plan that allows commercial use. Choose who records each video's voice.</CardDescription></CardHeader>
        <CardContent className="grid gap-5">
          <div role="radiogroup" aria-label="Who records the voice" className="grid gap-2 sm:grid-cols-2">
            {([["cloud", "Claude in the cloud", "Uses the ElevenLabs connector on your Claude routine. No key needed here."], ["pi", "This machine", "Uses the ElevenLabs key below. Also lists your voices with /voices."]] as const).map(([id, title, hint]) => (
              <button key={id} type="button" role="radio" aria-checked={s.voice_by === id} disabled={!!busy} onClick={() => s.voice_by !== id && put("by", { voice_by: id } as Partial<typeof f>, id === "cloud" ? "Claude in the cloud records the voice now." : "This machine records the voice now.")}
                className={`rounded-lg border p-3 text-left text-sm transition-colors ${s.voice_by === id ? "border-primary bg-primary/5" : "hover:bg-muted/60"}`}>
                <div className="font-medium">{title}</div><div className="text-muted-foreground mt-0.5">{hint}</div>
              </button>
            ))}
          </div>
          <form onSubmit={e => { e.preventDefault(); put("el", { elevenlabs: f.elevenlabs }, "ElevenLabs key saved.") }} className="grid gap-3">
            <Field label={s.voice_by === "pi" ? "API key" : "API key (optional)"} hint="At elevenlabs.io under Developers › API keys. Needed only when this machine records the voice, and for /voices and music beds." htmlFor="el"><SecretInput id="el" value={f.elevenlabs} onChange={e => setF({ ...f, elevenlabs: e.target.value })} saved={s.elevenlabs} /></Field>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={!f.elevenlabs || !!busy}>{busy === "el" && <Spinner />}Save key</Button>
              {s.elevenlabs && <Button type="button" variant="ghost" onClick={() => forget("elevenlabs")} disabled={!!busy}><TrashIcon />Remove</Button>}
            </div>
          </form>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Music and sound effects</CardTitle><CardDescription>Made by Claude in the cloud with your ElevenLabs connector, like the reels made by hand in Claude chats. Each one uses ElevenLabs credits.</CardDescription></CardHeader>
        <CardContent className="grid gap-5">
          <div role="radiogroup" aria-label="Music" className="grid gap-2 sm:grid-cols-3">
            {([["story", "Written for each story", "New music for every video, with the mood and tempo of its story."], ["bed", "The page's music", "Three music beds per page, used in turn."], ["off", "No music", "Only voices and sound effects."]] as const).map(([id, title, hint]) => (
              <button key={id} type="button" role="radio" aria-checked={s.sound_music === id} disabled={!!busy} onClick={() => s.sound_music !== id && put("music", { sound_music: id }, "Music choice saved.")}
                className={`rounded-lg border p-3 text-left text-sm transition-colors ${s.sound_music === id ? "border-primary bg-primary/5" : "hover:bg-muted/60"}`}>
                <div className="font-medium">{title}</div><div className="text-muted-foreground mt-0.5">{hint}</div>
              </button>
            ))}
          </div>
          <label className="flex items-start justify-between gap-4 text-sm">
            <span><span className="font-medium">Sound effects</span><span className="text-muted-foreground block mt-0.5">A few where the story needs them, like an auto horn, a temple bell or a whoosh.</span></span>
            <Switch checked={s.sound_effects} disabled={!!busy} onCheckedChange={v => put("fx", { sound_effects: v }, v ? "Sound effects on." : "Sound effects off.")} aria-label="Sound effects" />
          </label>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Jobs repository</CardTitle><CardDescription>A private GitHub repo with this project's <code className="text-foreground">CLAUDE.md</code> and <code className="text-foreground">studio/</code>. Jobs go in on a branch and the finished video comes back the same way.</CardDescription></CardHeader>
        <CardContent className="grid gap-5">
          <form onSubmit={e => { e.preventDefault(); put("repo", { repo: f.repo, branch: f.branch, git_name: f.git_name, git_email: f.git_email }, "Repository saved.") }} className="grid gap-4 sm:grid-cols-2">
            <Field label="Repository (SSH address)" htmlFor="repo" className="sm:col-span-2"><Input id="repo" value={f.repo} onChange={e => setF({ ...f, repo: e.target.value })} placeholder="git@github.com:you/reel-agents.git" className="font-mono" /></Field>
            <Field label="Branch" htmlFor="br"><Input id="br" value={f.branch} onChange={e => setF({ ...f, branch: e.target.value })} className="font-mono" /></Field>
            <div className="hidden sm:block" />
            <Field label="Name on job commits" htmlFor="gn"><Input id="gn" value={f.git_name} onChange={e => setF({ ...f, git_name: e.target.value })} autoComplete="name" /></Field>
            <Field label="Email on job commits" htmlFor="ge" hint="Your GitHub no-reply address keeps your email private."><Input id="ge" type="email" value={f.git_email} onChange={e => setF({ ...f, git_email: e.target.value })} /></Field>
            <div className="sm:col-span-2"><Button type="submit" disabled={!!busy}>{busy === "repo" && <Spinner />}Save repository</Button></div>
          </form>
          <div className="grid gap-3 rounded-lg border p-4">
            <div className="flex flex-wrap items-center justify-between gap-2"><div className="text-sm font-medium">Deploy key</div>{!s.deploy_key && <Button size="sm" variant="outline" onClick={key} disabled={!!busy}>{busy === "key" ? <Spinner /> : <KeyRoundIcon />}Make a deploy key</Button>}</div>
            {s.deploy_key ? (
              <>
                <p className="text-muted-foreground text-sm">Add this in the repo's Settings › Deploy keys, and tick <span className="text-foreground">Allow write access</span>.</p>
                <Command>{s.deploy_key}</Command>
              </>
            ) : <p className="text-muted-foreground text-sm">Lets this machine push jobs to that repo without your password. Only the public half ever leaves this machine.</p>}
          </div>
        </CardContent>
      </Card>

      <Card>
        <CardHeader><CardTitle>Claude in the cloud</CardTitle><CardDescription>A scheduled task with an API trigger renders each video.</CardDescription></CardHeader>
        <CardContent className="grid gap-5">
          <Steps>
            <li>At <Ext href="https://claude.ai/code/routines">claude.ai/code/routines</Ext> create a scheduled task. Prompt: the text of <code className="text-foreground">deploy/ROUTINE_PROMPT.txt</code>. Repository: the jobs repo only. Connectors: add ElevenLabs, so Claude can record the voice. If the routine's network is limited, it must be able to download from ElevenLabs.</li>
            <li>Environment: a new one, with <code className="text-foreground">deploy/cloud-setup.sh</code> as its setup script. Keep the ElevenLabs connector and remove the others; the job needs no other app.</li>
            <li>Trigger: API, with no schedule. Copy the Fire URL and token (the token is shown once).</li>
          </Steps>
          <form onSubmit={e => { e.preventDefault(); put("cloud", { cloud_url: f.cloud_url, cloud_token: f.cloud_token }, "Cloud link saved.") }} className="grid gap-4">
            <Field label="Fire URL" htmlFor="cu"><Input id="cu" value={f.cloud_url} onChange={e => setF({ ...f, cloud_url: e.target.value })} placeholder="https://api.anthropic.com/v1/claude_code/routines/…/fire" className="font-mono text-xs" /></Field>
            <Field label="Token" htmlFor="ct"><SecretInput id="ct" value={f.cloud_token} onChange={e => setF({ ...f, cloud_token: e.target.value })} saved={s.cloud_token} /></Field>
            <div className="flex flex-wrap gap-2">
              <Button type="submit" disabled={!f.cloud_url || !!busy}>{busy === "cloud" && <Spinner />}Save cloud link</Button>
              {s.cloud_token && <Button type="button" variant="ghost" onClick={() => forget("cloud")} disabled={!!busy}><TrashIcon />Remove</Button>}
            </div>
          </form>
        </CardContent>
        <CardFooter className="flex-col items-stretch gap-4 border-t">
          <div className="flex flex-wrap items-center gap-3">
            <Button variant="outline" onClick={check} disabled={!!busy}>{busy === "check" ? <Spinner /> : <FlaskConicalIcon />}Check voice and repository</Button>
            <span className="text-muted-foreground text-xs">A full test that renders a 5-second video: run <code>reel-agents test-cloud</code> in a terminal.</span>
          </div>
          {checks && (
            <ul className="grid gap-2">
              {checks.map(c => <li key={c.id} className="flex items-start gap-3 text-sm"><StatusIcon tone={c.ok ? "done" : "error"} className="size-4 translate-y-0.5" /><span className="font-medium capitalize">{c.id}</span><span className="text-muted-foreground min-w-0 break-words">{c.message}</span></li>)}
              {!checks.length && <li className="text-muted-foreground text-sm">Nothing to check yet.</li>}
            </ul>
          )}
        </CardFooter>
      </Card>
      {!s.ready && <Alert><AlertTitle>Scheduling works without this</AlertTitle><AlertDescription>Send the bot your own video with a line like “tomorrow 7pm, Instagram”, and it posts it on time.</AlertDescription></Alert>}
    </div>
  )
}
