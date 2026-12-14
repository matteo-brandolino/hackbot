import { useInfiniteQuery, useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { LayoutDashboard, Scissors } from "lucide-react"
import type { ExchangeSummary } from "@/client"
import { burpQuery, errorMessage, exchangesQuery } from "@/lib/api"
import { Status } from "./Status"

function Row({
  projectId,
  exchange,
}: {
  projectId: string
  exchange: ExchangeSummary
}) {
  const cut = exchange.request_truncated || exchange.response_truncated
  return (
    <li>
      <Link
        to="/projects/$projectId/exchanges/$exchangeId"
        params={{ projectId, exchangeId: exchange.id }}
        className="xrow"
        title={`${exchange.method} ${exchange.host}${exchange.path}`}
      >
        <span className="xline">
          <span className="xverb">{exchange.method}</span>
          <span className="xpath">{exchange.path}</span>
        </span>
        <span className="xline xmeta">
          <span className="xhost">{exchange.host || "unknown host"}</span>
          {cut && (
            <Scissors
              size={12}
              strokeWidth={2.25}
              role="img"
              aria-label="Incomplete"
            />
          )}
          <Status code={exchange.status} />
        </span>
      </Link>
    </li>
  )
}

function Vacant() {
  const { data: burp } = useQuery(burpQuery)
  if (burp && burp.state !== "connected") {
    return <p className="vacant">{burp.detail}</p>
  }
  return (
    <p className="vacant">
      Nothing captured yet. Browse the target through Burp, then press Sync
      Burp.
    </p>
  )
}

/** Raw captures, newest first. */
export function ExchangeList({ projectId }: { projectId: string }) {
  const list = useInfiniteQuery(exchangesQuery(projectId))
  const pages = list.data?.pages
  const count = pages?.[0]?.count ?? 0

  return (
    <nav className="rail" aria-label="Captured requests">
      <Link
        to="/projects/$projectId"
        params={{ projectId }}
        activeOptions={{ exact: true }}
        className="overview"
      >
        <LayoutDashboard size={15} strokeWidth={2.25} aria-hidden="true" />
        Project overview
      </Link>
      <h2 className="xhead">
        Captured requests
        {!!count && <span>{count.toLocaleString()}</span>}
      </h2>
      {list.isPending && (
        <div className="skeleton" role="status" aria-label="Loading requests">
          <span />
          <span />
          <span />
        </div>
      )}
      {list.isError && (
        <p className="vacant problem" role="alert">
          {errorMessage(list.error)}
        </p>
      )}
      {list.isSuccess && !count && <Vacant />}
      <ul>
        {pages?.flatMap((page) =>
          page.data.map((exchange) => (
            <Row key={exchange.id} projectId={projectId} exchange={exchange} />
          )),
        )}
      </ul>
      {list.hasNextPage && (
        <button
          type="button"
          className="btn ghost older"
          disabled={list.isFetchingNextPage}
          onClick={() => list.fetchNextPage()}
        >
          {list.isFetchingNextPage ? "Loading…" : "Show older requests"}
        </button>
      )}
    </nav>
  )
}
