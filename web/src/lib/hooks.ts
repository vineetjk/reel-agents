import * as React from "react"
import { api } from "@/lib/api"

/** Loads a JSON endpoint; `reload` fetches it again, `set` replaces the data after a save. */
export function useApi<T>(path: string, every?: number) {
  const [data, setData] = React.useState<T | null>(null)
  const [error, setError] = React.useState<string | null>(null)
  const reload = React.useCallback(async () => {
    try { setData(await api.get<T>(path)); setError(null) } catch (e) { setError((e as Error).message) }
  }, [path])
  React.useEffect(() => {
    reload()
    if (!every) return
    const t = window.setInterval(reload, every)
    return () => window.clearInterval(t)
  }, [reload, every])
  return { data, error, reload, set: setData }
}

/** Runs one action at a time and remembers whether it is busy. */
export function useAction() {
  const [busy, setBusy] = React.useState<string | null>(null)
  const run = React.useCallback(async <T,>(name: string, f: () => Promise<T>) => {
    setBusy(name)
    try { return await f() } finally { setBusy(null) }
  }, [])
  return { busy, run }
}
