import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { EyeOff, FileDigit, ImageOff, Scissors } from "lucide-react"
import { useState } from "react"
import type { ExchangeDetail } from "@/client"
import { RouteStrip } from "@/components/map/RouteStrip"
import { errorMessage, exchangeQuery } from "@/lib/api"
import { Status } from "./Status"

/** Beyond this, laying out the text makes the page stall. */
const SHOWN = 200_000

/** The message as captured: only the header names are tinted. */
function RawMessage({ raw }: { raw: string }) {
  const [all, setAll] = useState(false)
  const text = (all ? raw : raw.slice(0, SHOWN)).replace(/\r\n/g, "\n")
  const end = text.indexOf("\n\n")
  const head = end < 0 ? text : text.slice(0, end)
  const body = end < 0 ? "" : text.slice(end)
  const [start, ...headers] = head.split("\n")
  return (
    <>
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
      {!all && raw.length > SHOWN && (
        <button
          type="button"
          className="btn ghost more"
          onClick={() => setAll(true)}
        >
          Show all {raw.length.toLocaleString()} characters
        </button>
      )}
    </>
  )
}

const size = (bytes: number) =>
  bytes < 1024
    ? `${bytes} bytes`
    : bytes < 1024 ** 2
      ? `${(bytes / 1024).toFixed(1)} KB`
      : `${(bytes / 1024 ** 2).toFixed(1)} MB`

function Pane({
  title,
  raw,
  cut,
  binarySize,
  omittedSize = null,
}: {
  title: string
  raw: string | null
  cut: "size" | "source" | null
  binarySize: number | null
  omittedSize?: number | null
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
            {cut === "size"
              ? "Incomplete: this message is over 20 MB. Open it in Burp to read the rest."
              : "Incomplete: Burp's MCP server sent only the first part. Load the HackBot Bridge extension in Burp and sync again to complete it."}
          </span>
        </p>
      )}
      {raw === null ? (
        <p className="quiet">No response had been captured at sync time.</p>
      ) : (
        <RawMessage raw={raw} />
      )}
      {binarySize !== null && (
        <p className="binary">
          <FileDigit size={15} strokeWidth={2.25} aria-hidden="true" />
          Binary body, {size(binarySize)}. Open it in Burp to inspect it.
        </p>
      )}
      {omittedSize !== null && (
        <p className="binary">
          <ImageOff size={15} strokeWidth={2.25} aria-hidden="true" />
          Media body left out, {size(omittedSize)}. Open it in Burp to see it.
        </p>
      )}
    </section>
  )
}

const HIDDEN = {
  scope: "Hidden from the list: out of scope.",
  host: "Hidden from the list: its host is in the noise filter.",
  asset: "Hidden from the list: its extension is in the noise filter.",
} as const

/** Every time this request was captured; the list shows only the latest. */
function Captures({
  projectId,
  exchange,
}: {
  projectId: string
  exchange: ExchangeDetail
}) {
  const { captures, hits } = exchange
  if (hits < 2) return null
  return (
    <details className="captures" open={captures[0]?.id !== exchange.id}>
      <summary>Captured {hits.toLocaleString()} times</summary>
      <ul>
        {captures.map((capture) => (
          <li key={capture.id}>
            <Link
              to="/projects/$projectId/exchanges/$exchangeId"
              params={{ projectId, exchangeId: capture.id }}
            >
              <Status code={capture.status} />
              {new Date(capture.time).toLocaleString()}
            </Link>
          </li>
        ))}
      </ul>
      {hits > captures.length && (
        <p>The latest {captures.length} are listed.</p>
      )}
    </details>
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
  // Only our extension knows the time, and it cuts nothing but huge messages.
  const cause = exchange.captured_at ? "size" : "source"

  return (
    <main className="center">
      <div className="insphead">
        {exchange.endpoint_id && (
          <RouteStrip
            projectId={projectId}
            endpointId={exchange.endpoint_id}
            showPath
          />
        )}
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
          <span>
            {exchange.secure !== null &&
              (exchange.secure ? "https://" : "http://")}
            {exchange.host || "unknown host"}
          </span>
          {exchange.media_type && <span>{exchange.media_type}</span>}
          <span>
            {exchange.captured_at ? "captured" : "synced"}{" "}
            {new Date(
              exchange.captured_at ?? exchange.synced_at,
            ).toLocaleString()}
          </span>
        </p>
        {exchange.excluded_by && (
          <p className="rhidden">
            <EyeOff size={14} strokeWidth={2.25} aria-hidden="true" />
            {HIDDEN[exchange.excluded_by]}
          </p>
        )}
        <Captures projectId={projectId} exchange={exchange} />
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
          cut={exchange.request_truncated ? cause : null}
          binarySize={exchange.request_binary_size}
        />
        <Pane
          title="Response"
          raw={exchange.response}
          cut={exchange.response_truncated ? cause : null}
          binarySize={exchange.response_binary_size}
          omittedSize={exchange.response_omitted_size}
        />
      </div>
    </main>
  )
}
