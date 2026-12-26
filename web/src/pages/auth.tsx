import * as React from "react"
import { KeyRoundIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Card, CardContent, CardDescription, CardHeader, CardTitle } from "@/components/ui/card"
import { Input } from "@/components/ui/input"
import { Alert, AlertDescription } from "@/components/ui/alert"
import { Field, SecretInput, Spinner } from "@/components/common"
import { Logo } from "@/components/shell"
import { api } from "@/lib/api"
import { parseHash } from "@/lib/route"

function Frame({ children }: { children: React.ReactNode }) {
  return (
    <div className="flex min-h-dvh flex-col items-center justify-center gap-8 px-4 py-10">
      <Logo />
      <div className="w-full max-w-sm">{children}</div>
    </div>
  )
}

export function Welcome({ done }: { done: () => void }) {
  const [code, setCode] = React.useState(() => parseHash().params.get("code") ?? "")
  const [pw, setPw] = React.useState("")
  const [pw2, setPw2] = React.useState("")
  const [err, setErr] = React.useState<string | null>(null)
  const [busy, setBusy] = React.useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null)
    if (pw.length < 8) return setErr("Use at least 8 characters.")
    if (pw !== pw2) return setErr("The two passwords are different.")
    setBusy(true)
    try { await api.post("/api/auth/claim", { code, password: pw }); window.location.hash = "/overview"; done() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  return (
    <Frame>
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Welcome</CardTitle>
          <CardDescription>Choose a password for this setup page. You'll need it whenever you open it again.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="grid gap-5">
            <Field label="Setup code" htmlFor="code" hint="Printed when reel-agents started. Already filled in if you used the address it printed.">
              <Input id="code" value={code} onChange={e => setCode(e.target.value)} autoComplete="off" spellCheck={false} className="font-mono" required />
            </Field>
            <Field label="New password" htmlFor="pw"><SecretInput id="pw" value={pw} onChange={e => setPw(e.target.value)} autoComplete="new-password" required /></Field>
            <Field label="Repeat password" htmlFor="pw2"><SecretInput id="pw2" value={pw2} onChange={e => setPw2(e.target.value)} autoComplete="new-password" required /></Field>
            {err && <Alert variant="destructive"><AlertDescription>{err}</AlertDescription></Alert>}
            <Button type="submit" disabled={busy}>{busy ? <Spinner /> : <KeyRoundIcon />}Save password</Button>
          </form>
        </CardContent>
      </Card>
    </Frame>
  )
}

export function Login({ done }: { done: () => void }) {
  const [pw, setPw] = React.useState("")
  const [err, setErr] = React.useState<string | null>(null)
  const [busy, setBusy] = React.useState(false)
  const submit = async (e: React.FormEvent) => {
    e.preventDefault(); setErr(null); setBusy(true)
    try { await api.post("/api/auth/login", { password: pw }); done() } catch (e) { setErr((e as Error).message) } finally { setBusy(false) }
  }
  return (
    <Frame>
      <Card>
        <CardHeader>
          <CardTitle className="text-xl">Sign in</CardTitle>
          <CardDescription>Enter the password you chose for this setup page.</CardDescription>
        </CardHeader>
        <CardContent>
          <form onSubmit={submit} className="grid gap-5">
            <Field label="Password" htmlFor="pw"><SecretInput id="pw" value={pw} onChange={e => setPw(e.target.value)} autoComplete="current-password" autoFocus required /></Field>
            {err && <Alert variant="destructive"><AlertDescription>{err}</AlertDescription></Alert>}
            <Button type="submit" disabled={busy}>{busy && <Spinner />}Sign in</Button>
          </form>
        </CardContent>
      </Card>
      <p className="text-muted-foreground mt-4 text-center text-xs leading-relaxed">Forgot it? Delete <code className="text-foreground">admin.json</code> in the data folder and restart reel-agents to get a new setup code.</p>
    </Frame>
  )
}
