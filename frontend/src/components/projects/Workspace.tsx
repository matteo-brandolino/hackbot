import { useQuery } from "@tanstack/react-query"
import { Link, Outlet } from "@tanstack/react-router"
import { ExchangeList } from "@/components/exchanges/ExchangeList"
import { errorMessage, projectQuery } from "@/lib/api"

/** The three panes of an open project; the center one follows the URL. */
export function Workspace({ projectId }: { projectId: string }) {
  const { error } = useQuery(projectQuery(projectId))

  if (error) {
    return (
      <main className="page">
        <div className="page-in">
          <h1>This project can't be opened</h1>
          <p className="lede">{errorMessage(error)}</p>
          <Link to="/" className="btn confirm large">
            See all projects
          </Link>
        </div>
      </main>
    )
  }

  return (
    <div className="main">
      <ExchangeList projectId={projectId} />
      <Outlet />
      <aside className="notes" aria-label="Notes">
        <div className="nhead">Notes</div>
        <p className="vacant">You'll be able to keep notes on requests here.</p>
      </aside>
    </div>
  )
}
