import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import type { CSSProperties } from "react"
import { mapQuery } from "@/lib/api"
import { HostName } from "./HostName"
import { linesOf } from "./lines"

/** Stops drawn at once: a line can have hundreds. */
const SHOWN = 9

/** Where an endpoint sits on its line, with its neighbours to walk to. */
export function RouteStrip({
  projectId,
  endpointId,
  showPath = false,
}: {
  projectId: string
  endpointId: string
  showPath?: boolean
}) {
  const { data: map } = useQuery(mapQuery(projectId))
  const line = map
    ? linesOf(map).find((l) => l.endpoints.some((e) => e.id === endpointId))
    : undefined
  if (!line) return null
  const { endpoints } = line
  const index = endpoints.findIndex((e) => e.id === endpointId)
  const start = Math.max(
    0,
    Math.min(index - Math.floor(SHOWN / 2), endpoints.length - SHOWN),
  )
  const shown = endpoints.slice(start, start + SHOWN)
  return (
    <nav
      className="strip"
      aria-label={`Line ${line.name}`}
      style={{ "--line": line.colour } as CSSProperties}
    >
      <p>
        <strong>
          {line.name === line.host ? <HostName host={line.host} /> : line.name}
        </strong>{" "}
        stop {index + 1} of {endpoints.length}
        {showPath && (
          <span className="strip-path">{endpoints[index].path}</span>
        )}
      </p>
      <ol
        data-before={start > 0 || undefined}
        data-after={start + SHOWN < endpoints.length || undefined}
      >
        {shown.map((endpoint) => (
          <li key={endpoint.id}>
            <Link
              to="/projects/$projectId/endpoints/$endpointId"
              params={{ projectId, endpointId: endpoint.id }}
              className={endpoint.id === endpointId ? "here" : undefined}
              title={endpoint.path}
              aria-label={endpoint.path}
            />
          </li>
        ))}
      </ol>
    </nav>
  )
}
