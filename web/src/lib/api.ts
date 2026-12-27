export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) { super(message); this.status = status }
}

let onSignedOut: () => void = () => {}
export function whenSignedOut(f: () => void) { onSignedOut = f }

async function call<T>(method: string, path: string, body?: unknown): Promise<T> {
  const init: RequestInit = { method, credentials: "same-origin", headers: { Accept: "application/json" } }
  if (method !== "GET") {
    init.headers = { ...init.headers, "Content-Type": "application/json", "X-Reel": "1" }
    init.body = JSON.stringify(body ?? {})
  }
  let r: Response
  try { r = await fetch(path, init) } catch { throw new ApiError("Can't reach the machine. Is reel-agents still running?", 0) }
  const data = await r.json().catch(() => ({}))
  if (r.status === 401 && !path.startsWith("/api/auth")) onSignedOut()
  if (!r.ok) throw new ApiError(data.error || `Request failed (${r.status})`, r.status)
  return data as T
}

export const api = {
  get: <T,>(p: string) => call<T>("GET", p),
  post: <T,>(p: string, b?: unknown) => call<T>("POST", p, b),
  put: <T,>(p: string, b?: unknown) => call<T>("PUT", p, b),
  del: <T,>(p: string) => call<T>("DELETE", p),
}

export type Step = { id: string; title: string; done: boolean; optional: boolean }
export type ClaudeState = { installed: boolean; version: string | null; signed_in: boolean; token_saved?: boolean; method: string | null; last_test?: { ok: boolean; message: string; at: number } | null }
export type Overview = {
  version: string
  system: { os: string; arch: string; frozen: boolean }
  data_dir: string
  addresses: string[]
  agents: { running: boolean; since: number | null }
  steps: Step[]
  claude: ClaudeState
  connections: Record<string, Record<"instagram" | "facebook" | "youtube", boolean>>
  bot: string | null
  owner: string | null
  update: UpdateState
}
export type UpdateState = {
  current: string; latest: string | null; newer: boolean; notes: string | null; url: string | null; published: string | null; checked: number | null
  error: string | null; can_update: boolean; token_saved: boolean; busy: boolean; step: string | null; failed: string | null
}
export type StyleInfo = { id: string; number: number; name: string; guide: string; own: boolean; picture: "made" | "reference" | "sample"; kinds: string[] }
export type ContentType = { id: string; label: string; style: string | null }
export type StyleLibrary = { styles: StyleInfo[]; types: ContentType[] }
export type Check = { id: string; label: string; why: string; ok: boolean; required: boolean; detail: string; fix: string | null }
export type Platform = "instagram" | "facebook" | "youtube"
export type Mode = "api" | "manual" | "off"
export type CastMember = { about?: string; voice?: string; [look: string]: unknown }
export type Page = {
  id: string; name: string; theme: string; audience?: string; language: string; language_code?: string; tone?: string; style?: string
  seconds?: number; hashtags?: string[]; footer?: string; ai_label?: boolean; made_for_kids?: boolean; paused?: boolean; queue_target?: number
  schedule: { days: string[]; times: string[] }
  platforms: Partial<Record<Platform, Mode>>
  cast: Record<string, CastMember>; topics?: string[]; avoid?: string[]
  problems: string[]; accounts: Record<Platform, string | null>; yaml: string
}
export type Settings = Record<string, string | number | boolean | string[]>
export type Studio = { elevenlabs: boolean; cloud_url: string; cloud_token: boolean; repo: string; branch: string; git_name: string; git_email: string; deploy_key: string | null; ready: boolean; voice_by: "cloud" | "pi"; sound_music: "story" | "bed" | "off"; sound_effects: boolean }

export type MadeStep = { label: string; status: "done" | "now" | "you" | "warn" | "failed" | "wait"; note: string }
export type MadeVideo = {
  id: number; title: string; page: string; style: string; state: string; steps: MadeStep[]; error: string | null; tries: number
  next_try: number | null; session: string | null; can_retry: boolean; can_drop: boolean; created: number
}

export type OwnVideo = {
  id: number; state: "intake" | "draft" | "review" | "ready" | "posting" | "posted" | "failed"; made: boolean; style: string; title: string; post_title: string; page: string | null; caption: string; hashtags: string[]
  platforms: Platform[]; ai: boolean; due: number | null; due_local: string; when: string | null; slot: string | null; error: string | null
  info: { seconds?: number; width?: number; height?: number }; still: boolean; video: boolean; preview: string
  posts: { platform: Platform; status: string; url: string | null }[]
  version: number; versions: StyleVersion[]; can_pick: boolean
}
export type StyleVersion = { n: number; style: string; made: number; when: string; current: boolean; old_words: boolean; note: string }
