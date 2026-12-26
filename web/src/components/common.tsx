import * as React from "react"
import { toast } from "sonner"
import { CheckIcon, CircleAlertIcon, CircleCheckIcon, CircleDashedIcon, CopyIcon, EyeIcon, EyeOffIcon, Loader2Icon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Input } from "@/components/ui/input"
import { Label } from "@/components/ui/label"
import { cn } from "@/lib/utils"

export function PageHeader({ title, description, action }: { title: string; description?: React.ReactNode; action?: React.ReactNode }) {
  return (
    <div className="flex flex-col gap-3 sm:flex-row sm:items-end sm:justify-between">
      <div className="space-y-1">
        <h1 className="text-2xl font-semibold tracking-tight">{title}</h1>
        {description && <p className="text-muted-foreground max-w-2xl text-sm leading-relaxed">{description}</p>}
      </div>
      {action && <div className="flex shrink-0 gap-2">{action}</div>}
    </div>
  )
}

export function Field({ label, hint, htmlFor, children, className }: { label: string; hint?: React.ReactNode; htmlFor?: string; children: React.ReactNode; className?: string }) {
  const hintId = htmlFor ? `${htmlFor}-hint` : undefined
  return (
    <div className={cn("grid content-start gap-2", className)}>
      <Label htmlFor={htmlFor}>{label}</Label>
      {React.isValidElement(children) && hintId ? React.cloneElement(children as React.ReactElement<{ "aria-describedby"?: string }>, { "aria-describedby": hint ? hintId : undefined }) : children}
      {hint && <p id={hintId} className="text-muted-foreground text-xs leading-relaxed">{hint}</p>}
    </div>
  )
}

/** A password-style field. A saved secret is never shown; the placeholder only says that one is saved. */
export function SecretInput({ saved, ...props }: React.ComponentProps<typeof Input> & { saved?: boolean }) {
  const [show, setShow] = React.useState(false)
  return (
    <div className="relative">
      <Input {...props} type={show ? "text" : "password"} autoComplete="off" spellCheck={false} placeholder={saved ? "Saved. Paste a new one to replace it" : props.placeholder} className={cn("pr-10 font-mono", props.className)} />
      <button type="button" onClick={() => setShow(s => !s)} className="text-muted-foreground hover:text-foreground focus-visible:ring-ring/50 absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-r-md outline-none focus-visible:ring-[3px]" aria-label={show ? "Hide" : "Show"}>
        {show ? <EyeOffIcon className="size-4" /> : <EyeIcon className="size-4" />}
      </button>
    </div>
  )
}

export function CopyButton({ text, label = "Copy" }: { text: string; label?: string }) {
  const [done, setDone] = React.useState(false)
  const copy = async () => {
    try { await navigator.clipboard.writeText(text) } catch {
      const t = document.createElement("textarea"); t.value = text; document.body.appendChild(t); t.select(); document.execCommand("copy"); t.remove()
    }
    setDone(true); window.setTimeout(() => setDone(false), 1500)
  }
  return (
    <Button type="button" variant="ghost" size="icon" className="size-8 shrink-0" onClick={copy} aria-label={done ? "Copied" : label}>
      {done ? <CheckIcon className="text-success" /> : <CopyIcon />}
    </Button>
  )
}

export function Command({ children, className }: { children: string; className?: string }) {
  return (
    <div className={cn("bg-muted/60 flex items-start gap-1 rounded-md border py-1 pr-1 pl-3", className)}>
      <code className="min-w-0 flex-1 overflow-x-auto py-1.5 text-[13px] leading-relaxed break-all whitespace-pre-wrap">{children}</code>
      <CopyButton text={children} />
    </div>
  )
}

export type Tone = "done" | "todo" | "error" | "optional" | "busy"
export function StatusIcon({ tone, className }: { tone: Tone; className?: string }) {
  const c = cn("size-5 shrink-0", className)
  if (tone === "done") return <CircleCheckIcon className={cn(c, "text-success")} aria-label="Done" />
  if (tone === "error") return <CircleAlertIcon className={cn(c, "text-destructive")} aria-label="Needs attention" />
  if (tone === "busy") return <Loader2Icon className={cn(c, "text-muted-foreground animate-spin")} aria-label="Working" />
  return <CircleDashedIcon className={cn(c, "text-muted-foreground")} aria-label={tone === "optional" ? "Optional" : "Not done yet"} />
}

export function Spinner({ className }: { className?: string }) { return <Loader2Icon className={cn("size-4 animate-spin", className)} aria-hidden /> }

export function fail(e: unknown) { toast.error((e as Error).message || "That didn't work.") }

export function Steps({ children }: { children: React.ReactNode }) {
  return <ol className="text-muted-foreground [&>li]:marker:text-foreground list-decimal space-y-2 pl-5 text-sm leading-relaxed [&>li]:pl-1">{children}</ol>
}

export function Ext({ href, children }: { href: string; children: React.ReactNode }) {
  return <a href={href} target="_blank" rel="noreferrer noopener" className="text-foreground font-medium underline underline-offset-4 hover:no-underline">{children}</a>
}
