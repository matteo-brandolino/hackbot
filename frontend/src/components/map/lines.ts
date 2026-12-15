import type { EndpointSummary, MapPublic } from "@/client"

/** Not green nor red: those mean in scope and out of scope. */
const COLOURS = [
  "#f2b134",
  "#4a9fed",
  "#e0559b",
  "#2fb8ac",
  "#a78bfa",
  "#e8894a",
]
const NEUTRAL = "#6b7a99"

export type Line = {
  /** null for the endpoints whose area was deleted. */
  id: string | null
  name: string
  host: string | null
  colour: string
  static: boolean
  notes: number
  endpoints: EndpointSummary[]
}

export function linesOf(map: MapPublic): Line[] {
  const lines: Line[] = map.areas.map((area, index) => ({
    ...area,
    colour: area.static ? NEUTRAL : COLOURS[index % COLOURS.length],
  }))
  if (map.loose.length)
    lines.push({
      id: null,
      name: "No area",
      host: null,
      colour: NEUTRAL,
      static: false,
      notes: 0,
      endpoints: map.loose,
    })
  return lines
}

export const stops = (count: number) => `${count} stop${count === 1 ? "" : "s"}`
