import { Link } from "@tanstack/react-router"
import { LayoutDashboard } from "lucide-react"
import { useState } from "react"
import { ExchangeList } from "@/components/exchanges/ExchangeList"
import { AppMap } from "./AppMap"

const VIEWS = { map: "Map", requests: "Requests" } as const
type View = keyof typeof VIEWS

/** The left pane: the same traffic by structure, or in order of arrival. */
export function Rail({ projectId }: { projectId: string }) {
  const [view, setView] = useState<View>("map")
  return (
    <nav className="rail" aria-label="Project">
      <Link
        to="/projects/$projectId"
        params={{ projectId }}
        activeOptions={{ exact: true }}
        className="overview"
      >
        <LayoutDashboard size={15} strokeWidth={2.25} aria-hidden="true" />
        Project overview
      </Link>
      <fieldset className="seg views">
        <legend className="sr">Show traffic as</legend>
        {(Object.keys(VIEWS) as View[]).map((key) => (
          <label key={key}>
            <input
              type="radio"
              name="rail-view"
              checked={view === key}
              onChange={() => setView(key)}
            />
            {VIEWS[key]}
          </label>
        ))}
      </fieldset>
      {view === "map" ? (
        <AppMap projectId={projectId} />
      ) : (
        <ExchangeList projectId={projectId} />
      )}
    </nav>
  )
}
