import { useInfiniteQuery, useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { EyeOff, LayoutDashboard, Scissors } from "lucide-react"
import { useState } from "react"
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
          {exchange.hits > 1 && (
            <span
              className="xhits"
              title={`Captured ${exchange.hits.toLocaleString()} times`}
            >
              {exchange.hits.toLocaleString()}×
            </span>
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

/** Captured requests, newest first; a repeated one is listed once. */
export function ExchangeList({ projectId }: { projectId: string }) {
  const [showHidden, setShowHidden] = useState(false)
  const list = useInfiniteQuery(exchangesQuery(projectId, showHidden))
  const pages = list.data?.pages
  const count = pages?.[0]?.count ?? 0
  const hidden = pages?.[0]?.hidden ?? 0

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
        {showHidden ? "Hidden requests" : "Captured requests"}
        {!!count && <span>{count.toLocaleString()}</span>}
      </h2>
      {(hidden > 0 || showHidden) && (
        <button
          type="button"
          className="btn ghost hide"
          aria-pressed={showHidden}
          title="Kept, but excluded by the scope or the noise filter"
          onClick={() => setShowHidden(!showHidden)}
        >
          <EyeOff size={13} strokeWidth={2.25} aria-hidden="true" />
          {showHidden
            ? "Back to captured requests"
            : `${hidden.toLocaleString()} hidden`}
        </button>
      )}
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
      {list.isSuccess &&
        !count &&
        (showHidden || hidden ? (
          <p className="vacant">
            {showHidden
              ? "Nothing is hidden."
              : "Everything captured is hidden by the scope or the noise filter."}
          </p>
        ) : (
          <Vacant />
        ))}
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
