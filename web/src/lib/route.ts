import * as React from "react"

export function parseHash() {
  const raw = window.location.hash.replace(/^#\/?/, "")
  const [path, query = ""] = raw.split("?")
  return { path: path || "overview", params: new URLSearchParams(query) }
}

export function useRoute() {
  const [r, setR] = React.useState(parseHash)
  React.useEffect(() => {
    const on = () => setR(parseHash())
    window.addEventListener("hashchange", on)
    return () => window.removeEventListener("hashchange", on)
  }, [])
  return r
}

export function go(path: string) { window.location.hash = "/" + path }
