import * as React from "react"
import { Shell } from "@/components/shell"
import { Skeleton } from "@/components/ui/skeleton"
import { api, whenSignedOut, type Overview } from "@/lib/api"
import { useRoute } from "@/lib/route"
import { AccountsPage } from "@/pages/accounts"
import { ActivityPage } from "@/pages/activity"
import { Login, Welcome } from "@/pages/auth"
import { ClaudePage } from "@/pages/claude"
import { MachinePage } from "@/pages/machine"
import { MakingPage } from "@/pages/making"
import { OverviewPage } from "@/pages/overview"
import { PagesPage } from "@/pages/pages"
import { SettingsPage } from "@/pages/settings"
import { StudioPage } from "@/pages/studio"
import { SchedulePage } from "@/pages/schedule"
import { StylesPage } from "@/pages/styles"
import { TelegramPage } from "@/pages/telegram"

type Session = { claimed: boolean; signed_in: boolean; version: string }

export default function App() {
  const [session, setSession] = React.useState<Session | null>(null)
  const [overview, setOverview] = React.useState<Overview | null>(null)
  const { path } = useRoute()
  const check = React.useCallback(() => api.get<Session>("/api/session").then(setSession).catch(() => window.setTimeout(check, 3000)), [])
  const refresh = React.useCallback(() => { api.get<Overview>("/api/overview").then(setOverview).catch(() => {}) }, [])
  React.useEffect(() => { check(); whenSignedOut(check) }, [check])
  React.useEffect(() => {
    if (!session?.signed_in) return
    refresh(); const t = window.setInterval(refresh, 15000); return () => window.clearInterval(t)
  }, [session?.signed_in, refresh])
  React.useEffect(() => { window.scrollTo(0, 0) }, [path])

  if (!session) return <div className="mx-auto grid max-w-sm gap-4 px-4 py-24"><Skeleton className="h-8 w-40" /><Skeleton className="h-64" /></div>
  if (!session.claimed) return <Welcome done={check} />
  if (!session.signed_in) return <Login done={check} />

  const pages: Record<string, React.ReactNode> = {
    overview: <OverviewPage overview={overview} refresh={refresh} />,
    machine: <MachinePage overview={overview} />,
    claude: <ClaudePage refresh={refresh} />,
    telegram: <TelegramPage overview={overview} refresh={refresh} />,
    pages: <PagesPage refresh={refresh} />,
    schedule: <SchedulePage />,
    making: <MakingPage />,
    styles: <StylesPage />,
    accounts: <AccountsPage refresh={refresh} />,
    studio: <StudioPage refresh={refresh} />,
    settings: <SettingsPage overview={overview} refresh={refresh} />,
    activity: <ActivityPage />,
  }
  const current = pages[path] ? path : "overview"
  return <Shell current={current} overview={overview} refresh={refresh}>{pages[current]}</Shell>
}
