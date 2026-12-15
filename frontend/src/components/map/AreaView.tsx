import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import type { CSSProperties } from "react"
import { errorMessage, mapQuery } from "@/lib/api"
import { Station } from "./AppMap"
import { linesOf, stops } from "./lines"

/** A functional area on its own: its stops here, its notes alongside. */
export function AreaView({
  projectId,
  areaId,
}: {
  projectId: string
  areaId: string
}) {
  const { data: map, error } = useQuery(mapQuery(projectId))
  const line = map && linesOf(map).find((l) => l.id === areaId)

  if (error || (map && !line)) {
    return (
      <main className="center home">
        <div className="home-in">
          <h1>This area can't be opened</h1>
          <p className="lede">
            {error
              ? errorMessage(error)
              : "It is no longer on the map. If you deleted it, its notes are now on the project."}
          </p>
          <Link
            to="/projects/$projectId"
            params={{ projectId }}
            className="btn confirm large"
          >
            Project overview
          </Link>
        </div>
      </main>
    )
  }
  if (!line) return <main className="center" aria-busy="true" />

  return (
    <main className="center">
      <div
        className="insphead areahead"
        style={{ "--line": line.colour } as CSSProperties}
      >
        <Link
          to="/projects/$projectId"
          params={{ projectId }}
          className="back narrow-only"
        >
          Back to the map
        </Link>
        <h1>{line.name}</h1>
        <p className="rsub">
          {line.host && line.host !== line.name && <span>{line.host}</span>}
          <span>{stops(line.endpoints.length)}</span>
        </p>
      </div>
      <div className="endbody">
        {line.endpoints.length ? (
          <section
            className="area areastops"
            aria-label="Endpoints"
            style={{ "--line": line.colour } as CSSProperties}
          >
            <ul>
              {line.endpoints.map((endpoint) => (
                <Station
                  key={endpoint.id}
                  projectId={projectId}
                  endpoint={endpoint}
                  here={false}
                />
              ))}
            </ul>
          </section>
        ) : (
          <p className="quiet">
            No endpoints here yet. Open one and choose this area for it.
          </p>
        )}
      </div>
    </main>
  )
}
