import * as React from "react"
import { ExternalLinkIcon, UnlinkIcon } from "lucide-react"
import { toast } from "sonner"
import { Badge } from "@/components/ui/badge"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Dialog, DialogContent, DialogDescription, DialogFooter, DialogHeader, DialogTitle } from "@/components/ui/dialog"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { Select, SelectContent, SelectItem, SelectTrigger, SelectValue } from "@/components/ui/select"
import { Skeleton } from "@/components/ui/skeleton"
import { Ext, Field, PageHeader, SecretInput, Spinner, Steps, fail } from "@/components/common"
import { api, type Page, type Platform } from "@/lib/api"
import { useAction, useApi } from "@/lib/hooks"

type MetaPage = { id: string; name: string; instagram: string | null }

function MetaDialog({ page, open, close, done }: { page: Page | null; open: boolean; close: () => void; done: () => void }) {
  const [f, setF] = React.useState({ app_id: "", app_secret: "", user_token: "" })
  const [found, setFound] = React.useState<{ nonce: string; pages: MetaPage[] } | null>(null)
  const [choice, setChoice] = React.useState("")
  const { busy, run } = useAction()
  React.useEffect(() => { if (!open) { setFound(null); setChoice(""); setF({ app_id: "", app_secret: "", user_token: "" }) } }, [open])
  const find = (e: React.FormEvent) => { e.preventDefault(); run("find", async () => {
    try { const r = await api.post<{ nonce: string; pages: MetaPage[] }>("/api/meta/pages", f); setFound(r); setChoice(r.pages[0]?.id ?? "") } catch (e) { fail(e) }
  }) }
  const connect = () => run("connect", async () => {
    try { const r = await api.post<{ facebook: string; instagram: string | null }>("/api/meta/connect", { nonce: found!.nonce, facebook_page: choice, page: page!.id }); toast.success(`Connected ${r.facebook}${r.instagram ? ` and @${r.instagram}` : ""}.`); close(); done() } catch (e) { fail(e) }
  })
  return (
    <Dialog open={open} onOpenChange={o => !o && close()}>
      <DialogContent className="sm:max-w-xl">
        <DialogHeader><DialogTitle>Connect Instagram and Facebook</DialogTitle><DialogDescription>For {page?.name}. The token is turned into a lasting one and kept on this machine only.</DialogDescription></DialogHeader>
        {!found ? (
          <form onSubmit={find} className="grid gap-4">
            <Steps>
              <li>Make Instagram a professional account and link it to your Facebook Page.</li>
              <li>At <Ext href="https://developers.facebook.com/apps">developers.facebook.com</Ext> create a Business app, add Facebook Login for Business, and switch the app to Live.</li>
              <li>In Graph API Explorer make a user token with <code className="text-foreground text-xs">pages_show_list, pages_read_engagement, pages_manage_posts, instagram_basic, instagram_content_publish, instagram_manage_insights</code>, and tick your Page.</li>
            </Steps>
            <div className="grid gap-4 sm:grid-cols-2">
              <Field label="App ID" htmlFor="m-id"><Input id="m-id" value={f.app_id} onChange={e => setF({ ...f, app_id: e.target.value })} inputMode="numeric" className="font-mono" required /></Field>
              <Field label="App secret" htmlFor="m-sec"><SecretInput id="m-sec" value={f.app_secret} onChange={e => setF({ ...f, app_secret: e.target.value })} required /></Field>
            </div>
            <Field label="User token" htmlFor="m-tok"><SecretInput id="m-tok" value={f.user_token} onChange={e => setF({ ...f, user_token: e.target.value })} required /></Field>
            <DialogFooter><Button type="submit" disabled={!!busy}>{busy && <Spinner />}Find my Pages</Button></DialogFooter>
          </form>
        ) : (
          <div className="grid gap-4">
            <div className="grid content-start gap-2">
              <Label htmlFor="m-pick">Facebook Page for {page?.name}</Label>
              <Select value={choice} onValueChange={setChoice}>
                <SelectTrigger id="m-pick"><SelectValue placeholder="Choose a Page" /></SelectTrigger>
                <SelectContent>{found.pages.map(p => <SelectItem key={p.id} value={p.id}>{p.name} · {p.instagram ? `@${p.instagram}` : "no Instagram linked"}</SelectItem>)}</SelectContent>
              </Select>
            </div>
            <DialogFooter><Button variant="outline" onClick={() => setFound(null)}>Back</Button><Button onClick={connect} disabled={!choice || !!busy}>{busy && <Spinner />}Connect</Button></DialogFooter>
          </div>
        )}
      </DialogContent>
    </Dialog>
  )
}

function YouTubeDialog({ page, open, close, done }: { page: Page | null; open: boolean; close: () => void; done: () => void }) {
  const [url, setUrl] = React.useState<{ url: string; redirect: string } | null>(null)
  const [back, setBack] = React.useState("")
  const { busy, run } = useAction()
  React.useEffect(() => {
    if (!open || !page) return
    setUrl(null); setBack("")
    api.post<{ url: string; redirect: string }>("/api/google/start", { page: page.id }).then(setUrl).catch(e => { fail(e); close() })
  }, [open, page, close])
  const finish = (e: React.FormEvent) => { e.preventDefault(); run("finish", async () => {
    try { const r = await api.post<{ youtube: string }>("/api/google/finish", { address: back }); toast.success(`Connected YouTube: ${r.youtube}`); close(); done() } catch (e) { fail(e) }
  }) }
  const local = ["localhost", "127.0.0.1"].includes(window.location.hostname)
  return (
    <Dialog open={open} onOpenChange={o => !o && close()}>
      <DialogContent>
        <DialogHeader><DialogTitle>Connect YouTube</DialogTitle><DialogDescription>For {page?.name}. Sign in with the Google account that owns the channel.</DialogDescription></DialogHeader>
        {!url ? <Skeleton className="h-24" /> : (
          <form onSubmit={finish} className="grid gap-4">
            <Steps>
              <li><Ext href={url.url}>Open Google's sign-in</Ext>, choose the channel and allow access.</li>
              {local ? <li>The browser comes back here by itself. If it doesn't, copy the address it shows and paste it below.</li>
                : <li>Google then sends you to a page that doesn't load (it points at <code className="text-foreground text-xs">localhost</code>). That's expected: copy that page's whole address from the address bar and paste it below.</li>}
            </Steps>
            <Field label="Address from the browser" htmlFor="y-back"><Input id="y-back" value={back} onChange={e => setBack(e.target.value)} placeholder="http://localhost:8090/api/oauth/google?state=…" className="font-mono text-xs" /></Field>
            <DialogFooter><Button type="button" variant="outline" asChild><a href={url.url} target="_blank" rel="noreferrer noopener"><ExternalLinkIcon />Open sign-in</a></Button><Button type="submit" disabled={!back || !!busy}>{busy && <Spinner />}Finish</Button></DialogFooter>
          </form>
        )}
      </DialogContent>
    </Dialog>
  )
}

export function AccountsPage({ refresh }: { refresh: () => void }) {
  const pages = useApi<Page[]>("/api/pages")
  const google = useApi<{ saved: boolean; client_id: string }>("/api/google/client")
  const [gc, setGc] = React.useState({ client_id: "", client_secret: "" })
  const [meta, setMeta] = React.useState<Page | null>(null)
  const [yt, setYt] = React.useState<Page | null>(null)
  const { busy, run } = useAction()
  const closeMeta = React.useCallback(() => setMeta(null), [])
  const closeYt = React.useCallback(() => setYt(null), [])
  const reload = () => { pages.reload(); refresh() }
  const saveGoogle = (e: React.FormEvent) => { e.preventDefault(); run("google", async () => {
    try { await api.put("/api/google/client", gc); setGc({ client_id: "", client_secret: "" }); toast.success("Google client saved."); google.reload() } catch (e) { fail(e) }
  }) }
  const unlink = (p: Page, pl: Platform) => run(`un-${p.id}-${pl}`, async () => { try { await api.del(`/api/pages/${p.id}/accounts/${pl}`); toast.success("Disconnected."); reload() } catch (e) { fail(e) } })
  const note = (p: Page, pl: Platform) => {
    const mode = p.platforms[pl] ?? "off"
    if (mode === "off") return "Turned off for this page"
    if (mode === "manual") return "Videos are sent to you to post"
    if (!p.accounts[pl]) return pl === "facebook" ? "Connects with Instagram's button" : "Sent to you until connected"
    return "Posts automatically"
  }
  const row = (p: Page, pl: Platform, label: string, connect?: () => void) => (
    <div className="flex flex-wrap items-center gap-3 py-3">
      <div className="w-24 text-sm font-medium">{label}</div>
      {p.accounts[pl] ? <Badge variant="success">{p.accounts[pl]}</Badge> : <Badge variant="outline">Not connected</Badge>}
      <span className="text-muted-foreground text-xs">{note(p, pl)}</span>
      <div className="ml-auto flex gap-2">
        {p.accounts[pl] && <Button variant="ghost" size="sm" onClick={() => unlink(p, pl)} disabled={!!busy}><UnlinkIcon />Disconnect</Button>}
        {connect && (pl === "youtube" && !google.data?.saved
          ? <span className="text-muted-foreground text-xs">Save the Google app below first</span>
          : <Button variant="outline" size="sm" onClick={connect}>{p.accounts[pl] ? "Reconnect" : "Connect"}</Button>)}
      </div>
    </div>
  )
  return (
    <div className="grid grid-cols-1 gap-6">
      <PageHeader title="Connections" description="Connect a page's accounts so videos post by themselves. Until then the bot sends you each video and caption at posting time." />
      {!pages.data ? <Skeleton className="h-48" /> : pages.data.map(p => (
        <Card key={p.id}>
          <CardHeader><CardTitle>{p.name}</CardTitle><CardDescription>Choose per platform on the Pages screen whether to post automatically.</CardDescription></CardHeader>
          <CardContent className="divide-y">
            {row(p, "instagram", "Instagram", () => setMeta(p))}
            {row(p, "facebook", "Facebook")}
            {row(p, "youtube", "YouTube", () => setYt(p))}
          </CardContent>
        </Card>
      ))}
      <Card>
        <CardHeader>
          <CardTitle>Google app for YouTube</CardTitle>
          <CardDescription>{google.data?.saved ? <>Saved: <span className="font-mono text-xs">{google.data.client_id}</span></> : "Needed once, before connecting any YouTube channel."}</CardDescription>
        </CardHeader>
        <CardContent className="grid gap-5">
          <Steps>
            <li>In <Ext href="https://console.cloud.google.com/apis/library/youtube.googleapis.com">Google Cloud</Ext>, enable YouTube Data API v3.</li>
            <li>Create an OAuth client of type <span className="text-foreground">Desktop app</span>, and set the consent screen to <span className="text-foreground">In production</span> (in Testing, the sign-in expires after a week).</li>
            <li>Google keeps API uploads private until it has audited your project, so pages start with YouTube set to “send to me”.</li>
          </Steps>
          <form onSubmit={saveGoogle} className="grid gap-4 sm:grid-cols-2">
            <Field label="Client ID" htmlFor="g-id"><Input id="g-id" value={gc.client_id} onChange={e => setGc({ ...gc, client_id: e.target.value })} placeholder="…apps.googleusercontent.com" className="font-mono" /></Field>
            <Field label="Client secret" htmlFor="g-sec"><SecretInput id="g-sec" value={gc.client_secret} onChange={e => setGc({ ...gc, client_secret: e.target.value })} saved={google.data?.saved} /></Field>
            <div><Button type="submit" disabled={!gc.client_id || !gc.client_secret || !!busy}>{busy === "google" && <Spinner />}Save Google app</Button></div>
          </form>
        </CardContent>
      </Card>
      <MetaDialog page={meta} open={!!meta} close={closeMeta} done={reload} />
      <YouTubeDialog page={yt} open={!!yt} close={closeYt} done={reload} />
    </div>
  )
}
