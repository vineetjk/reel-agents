import * as React from "react"
import { BotIcon, CalendarClockIcon, ClapperboardIcon, CpuIcon, LayoutDashboardIcon, LinkIcon, ListChecksIcon, LogOutIcon, MenuIcon, MonitorIcon, MoonIcon, PaletteIcon, ScrollTextIcon, SettingsIcon, SparklesIcon, SunIcon, TvMinimalPlayIcon } from "lucide-react"
import { Button } from "@/components/ui/button"
import { Sheet, SheetContent, SheetDescription, SheetTitle } from "@/components/ui/sheet"
import { Separator } from "@/components/ui/separator"
import { UpdateBanner } from "@/components/update"
import { api, type Overview } from "@/lib/api"
import { useTheme } from "@/lib/theme"
import { cn } from "@/lib/utils"

export const NAV = [
  { path: "overview", label: "Overview", icon: LayoutDashboardIcon, step: null },
  { path: "machine", label: "This machine", icon: CpuIcon, step: "system" },
  { path: "claude", label: "Claude Code", icon: SparklesIcon, step: "claude" },
  { path: "telegram", label: "Telegram", icon: BotIcon, step: "telegram" },
  { path: "pages", label: "Pages", icon: TvMinimalPlayIcon, step: "pages" },
  { path: "schedule", label: "Schedule", icon: CalendarClockIcon, step: null },
  { path: "making", label: "Being made", icon: ListChecksIcon, step: null },
  { path: "styles", label: "Styles", icon: PaletteIcon, step: null },
  { path: "accounts", label: "Connections", icon: LinkIcon, step: "accounts" },
  { path: "studio", label: "Video studio", icon: ClapperboardIcon, step: "studio" },
  { path: "settings", label: "Settings", icon: SettingsIcon, step: null },
  { path: "activity", label: "Activity", icon: ScrollTextIcon, step: null },
] as const

export function Logo({ className }: { className?: string }) {
  return (
    <div className={cn("flex items-center gap-2.5", className)}>
      <img src="/favicon.svg" alt="" className="size-8 shrink-0" />
      <div className="leading-tight">
        <div className="text-sm font-semibold">Reel agents</div>
        <div className="text-muted-foreground text-xs">Setup</div>
      </div>
    </div>
  )
}

function ThemeSwitch() {
  const { theme, setTheme } = useTheme()
  const next = theme === "light" ? "dark" : theme === "dark" ? "system" : "light"
  const Icon = theme === "light" ? SunIcon : theme === "dark" ? MoonIcon : MonitorIcon
  return (
    <Button variant="ghost" size="icon" onClick={() => setTheme(next)} aria-label={`Theme: ${theme}. Switch to ${next}`} title={`Theme: ${theme}`}>
      <Icon />
    </Button>
  )
}

function Nav({ current, overview, onPick }: { current: string; overview: Overview | null; onPick?: () => void }) {
  const done = new Map(overview?.steps.map(s => [s.id, s.done]) ?? [])
  return (
    <nav className="grid gap-0.5" aria-label="Setup sections">
      {NAV.map(n => {
        const active = current === n.path
        const state = n.step ? done.get(n.step) : undefined
        return (
          <a key={n.path} href={`#/${n.path}`} onClick={onPick} aria-current={active ? "page" : undefined}
            className={cn("focus-visible:ring-ring/50 flex h-9 items-center gap-3 rounded-md px-3 text-sm font-medium outline-none transition-colors focus-visible:ring-[3px]",
              active ? "bg-accent text-accent-foreground" : "text-muted-foreground hover:bg-accent/60 hover:text-foreground")}>
            <n.icon className="size-4 shrink-0" aria-hidden />
            <span className="flex-1 truncate">{n.label}</span>
            {state !== undefined && <span className={cn("size-1.5 rounded-full", state ? "bg-success" : "bg-muted-foreground/40")} aria-label={state ? "done" : "not done"} />}
          </a>
        )
      })}
    </nav>
  )
}

export function Shell({ current, overview, refresh, children }: { current: string; overview: Overview | null; refresh: () => void; children: React.ReactNode }) {
  const [open, setOpen] = React.useState(false)
  const logout = async () => { await api.post("/api/auth/logout").catch(() => {}); window.location.hash = "/"; window.location.reload() }
  const footer = (
    <div className="grid gap-3">
      <Separator />
      <div className="flex items-center justify-between gap-2 px-1">
        <div className="text-muted-foreground min-w-0 truncate text-xs">{overview?.update?.newer && <a href="#/settings" className="bg-brand mr-1.5 inline-block size-1.5 rounded-full align-middle" aria-label={`Update ${overview.update.latest} available`} title={`${overview.update.latest} is available`} />}v{overview?.version ?? "…"} · {overview ? `${overview.system.os} ${overview.system.arch}` : ""}</div>
        <div className="flex">
          <ThemeSwitch />
          <Button variant="ghost" size="icon" onClick={logout} aria-label="Sign out" title="Sign out"><LogOutIcon /></Button>
        </div>
      </div>
    </div>
  )
  return (
    <div className="min-h-dvh lg:grid lg:grid-cols-[16rem_1fr]">
      <a href="#main" onClick={e => { e.preventDefault(); document.getElementById("main")?.focus() }} className="bg-popover text-popover-foreground focus:ring-ring sr-only rounded-md border px-3 py-2 text-sm font-medium shadow-lg focus:not-sr-only focus:fixed focus:top-3 focus:left-3 focus:z-[60] focus:ring-2">Skip to content</a>
      <div className="bg-sidebar hidden border-r lg:block">
        <aside className="sticky top-0 flex h-dvh flex-col gap-6 p-4">
          <Logo className="px-1 pt-1" />
          <div className="flex-1 overflow-y-auto"><Nav current={current} overview={overview} /></div>
          {footer}
        </aside>
      </div>
      <header className="bg-background/85 supports-[backdrop-filter]:bg-background/70 sticky top-0 z-40 flex h-14 items-center gap-3 border-b px-4 backdrop-blur lg:hidden">
        <Button variant="ghost" size="icon" onClick={() => setOpen(true)} aria-label="Open menu"><MenuIcon /></Button>
        <Logo />
        <div className="ml-auto"><ThemeSwitch /></div>
      </header>
      <Sheet open={open} onOpenChange={setOpen}>
        <SheetContent className="gap-6 p-4">
          <SheetTitle className="sr-only">Menu</SheetTitle>
          <SheetDescription className="sr-only">Setup sections</SheetDescription>
          <Logo className="px-1 pt-1" />
          <div className="flex-1 overflow-y-auto"><Nav current={current} overview={overview} onPick={() => setOpen(false)} /></div>
          {footer}
        </SheetContent>
      </Sheet>
      <main id="main" tabIndex={-1} className="outline-none mx-auto w-full min-w-0 max-w-5xl px-4 py-6 sm:px-6 lg:px-10 lg:py-10"><UpdateBanner state={overview?.update} refresh={refresh} />{children}</main>
    </div>
  )
}
