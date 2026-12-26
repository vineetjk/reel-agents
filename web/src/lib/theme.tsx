import * as React from "react"

type Theme = "light" | "dark" | "system"
type Ctx = { theme: Theme; resolved: "light" | "dark"; setTheme: (t: Theme) => void }
const ThemeContext = React.createContext<Ctx>({ theme: "system", resolved: "light", setTheme: () => {} })

function systemDark() { return window.matchMedia("(prefers-color-scheme: dark)").matches }

export function ThemeProvider({ children }: { children: React.ReactNode }) {
  const [theme, setThemeState] = React.useState<Theme>(() => (localStorage.getItem("theme") as Theme) || "system")
  const [sys, setSys] = React.useState(systemDark())
  React.useEffect(() => {
    const m = window.matchMedia("(prefers-color-scheme: dark)")
    const on = () => setSys(m.matches)
    m.addEventListener("change", on)
    return () => m.removeEventListener("change", on)
  }, [])
  const resolved = theme === "system" ? (sys ? "dark" : "light") : theme
  React.useEffect(() => { document.documentElement.classList.toggle("dark", resolved === "dark") }, [resolved])
  const setTheme = (t: Theme) => { localStorage.setItem("theme", t); setThemeState(t) }
  return <ThemeContext.Provider value={{ theme, resolved, setTheme }}>{children}</ThemeContext.Provider>
}

export const useTheme = () => React.useContext(ThemeContext)
