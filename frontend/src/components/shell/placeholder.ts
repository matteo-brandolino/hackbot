// Placeholder content for the Phase-1 scaffold shell. There is no backend
// wiring yet (no projects / ingest / map / notes); this stands in so the
// "Transit map" composition can be seen and exercised by hand. Ticket 02+
// replace it with real data from the API.

export type LineKey = "auth" | "profile" | "checkout" | "search" | "admin"

export interface Stop {
  method: string
  path: string
  active?: boolean
}

export interface TransitLine {
  key: LineKey
  name: string
  color: string
  stops: number
  inScope: boolean
  samples: Stop[]
}

export const PROJECT = {
  name: "acme-corp",
  platform: "Intigriti",
  zone: "zone A · in-scope",
  linesInScope: 4,
  linesOut: 1,
}

export const LINES: TransitLine[] = [
  {
    key: "auth",
    name: "Authentication",
    color: "var(--amber)",
    stops: 8,
    inScope: true,
    samples: [
      { method: "POST", path: "/auth/login", active: true },
      { method: "POST", path: "/auth/refresh" },
    ],
  },
  {
    key: "profile",
    name: "Profile",
    color: "var(--pink)",
    stops: 12,
    inScope: true,
    samples: [{ method: "GET", path: "/users/{id}" }],
  },
  {
    key: "checkout",
    name: "Checkout",
    color: "var(--green)",
    stops: 7,
    inScope: true,
    samples: [],
  },
  {
    key: "search",
    name: "Search",
    color: "var(--blue)",
    stops: 5,
    inScope: true,
    samples: [],
  },
  {
    key: "admin",
    name: "Admin API",
    color: "var(--red)",
    stops: 0,
    inScope: false,
    samples: [],
  },
]

export const SELECTED = {
  method: "POST",
  path: "/api/v1/auth/login",
  line: "Authentication",
  stop: 1,
  stopCount: 8,
  observed: 34,
  request: {
    startLine: "POST /api/v1/auth/login HTTP/2",
    headers: [
      ["host", "api.acme-corp.io"],
      ["content-type", "application/json"],
    ],
    body: [
      "{",
      '  "email": "obs@acme.io",',
      '  "password": "•••••••",',
      '  "device_id": "a91f-…"',
      "}",
    ],
  },
  response: {
    status: "200 OK",
    headers: [
      ["set-cookie", "sid=…; HttpOnly"],
      ["content-type", "application/json"],
    ],
    body: [
      "{",
      '  "token": "ey…",',
      '  "user_id": 4471,',
      '  "role": "member"',
      "}",
    ],
  },
}

export interface Note {
  author: string
  kind: "human" | "ai"
  time: string
  body: string
}

export const NOTES: Note[] = [
  {
    author: "you",
    kind: "human",
    time: "20:31",
    body: "device_id accepted pre-auth — try linking it to another account's session.",
  },
  {
    author: "qwen3",
    kind: "ai",
    time: "low confidence",
    body: "Numeric user_id in the response → sequential IDOR candidate on the Profile line.",
  },
]
