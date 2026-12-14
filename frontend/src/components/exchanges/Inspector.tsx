import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Scissors } from "lucide-react"
import { errorMessage, exchangeQuery } from "@/lib/api"
import { Status } from "./Status"

/** The message as captured: only the header names are tinted. */
function RawMessage({ raw }: { raw: string }) {
  const text = raw.replace(/\r\n/g, "\n")
  const end = text.indexOf("\n\n")
  const head = end < 0 ? text : text.slice(0, end)
  const body = end < 0 ? "" : text.slice(end)
  const [start, ...headers] = head.split("\n")
  return (
    <pre className="code raw">
      <span className="start">{start}</span>
      {headers.map((line, index) => {
        const colon = line.indexOf(":")
        return (
          <span key={`${index}-${line}`}>
            {"\n"}
            <span className="hk">{line.slice(0, Math.max(colon, 0))}</span>
            {line.slice(Math.max(colon, 0))}
          </span>
        )
      })}
      {body}
    </pre>
  )
}

function Pane({
  title,
  raw,
  cut,
}: {
  title: string
  raw: string | null
  cut: boolean
}) {
  return (
    // Focusable so that the keyboard can scroll it.
    // biome-ignore lint/a11y/noNoninteractiveTabindex: scrollable region
    <section className="pane" aria-label={title} tabIndex={0}>
      <h2 className="plab">{title}</h2>
      {cut && (
        <p className="cut">
          <Scissors size={14} strokeWidth={2.25} aria-hidden="true" />
          <span>
            Incomplete. Burp's MCP server sends about 5,000 characters per
            exchange: open it in Burp to read the rest.
          </span>
        </p>
      )}
      {raw === null ? (
        <p className="quiet">No response had been captured at sync time.</p>
      ) : (
        <RawMessage raw={raw} />
      )}
    </section>
  )
}

export function Inspector({
  projectId,
  exchangeId,
}: {
  projectId: string
  exchangeId: string
}) {
  const { data: exchange, error } = useQuery(
    exchangeQuery(projectId, exchangeId),
  )

  if (error) {
    return (
      <main className="center home">
        <div className="home-in">
          <h1>This request can't be opened</h1>
          <p className="lede">{errorMessage(error)}</p>
        </div>
      </main>
    )
  }
  if (!exchange) return <main className="center" aria-busy="true" />

  return (
    <main className="center">
      <div className="insphead">
        <Link
          to="/projects/$projectId"
          params={{ projectId }}
          className="back narrow-only"
        >
          Project overview
        </Link>
        <h1 className="rtitle">
          <span className="verb">{exchange.method}</span>
          <span className="rpath" title={exchange.path}>
            {exchange.path}
          </span>
        </h1>
        <p className="rsub">
          <Status code={exchange.status} />
          <span>{exchange.host || "unknown host"}</span>
          {exchange.media_type && <span>{exchange.media_type}</span>}
          <span>synced {new Date(exchange.synced_at).toLocaleString()}</span>
        </p>
        {exchange.comment && (
          <p className="rcomment">
            <strong>Comment in Burp:</strong> {exchange.comment}
          </p>
        )}
      </div>
      <div className="cols">
        <Pane
          title="Request"
          raw={exchange.request}
          cut={exchange.request_truncated}
        />
        <Pane
          title="Response"
          raw={exchange.response}
          cut={exchange.response_truncated}
        />
      </div>
    </main>
  )
}
