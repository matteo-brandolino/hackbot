import {
  Check,
  ChevronDown,
  Plus,
  RefreshCw,
  ShieldCheck,
  X,
} from "lucide-react"
import type { ReactNode } from "react"
import {
  LINES,
  NOTES,
  type Note,
  PROJECT,
  SELECTED,
  type Stop,
  type TransitLine,
} from "./placeholder"
import "./shell.css"

function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
      <title>Interchange</title>
      <circle
        cx="10"
        cy="10"
        r="7.2"
        fill="none"
        stroke="#f2b134"
        strokeWidth="2.8"
      />
      <circle cx="10" cy="10" r="2.4" fill="#f2b134" />
    </svg>
  )
}

function Header() {
  return (
    <header className="hdr">
      <div className="brand">
        <BrandMark />
        <span className="wordmark">
          Inter<b>change</b>
        </span>
      </div>

      <button type="button" className="proj">
        <span className="dot" />
        {PROJECT.name}
        <span className="sep">·</span>
        {PROJECT.platform}
        <ChevronDown className="chev" size={15} strokeWidth={2.25} />
      </button>

      <div className="scope">
        <span className="zone">
          <ShieldCheck size={13} strokeWidth={2.25} />
          {PROJECT.zone}
        </span>
        <span>
          {PROJECT.linesInScope} lines ·{" "}
          <span className="out">{PROJECT.linesOut} out</span>
        </span>
      </div>

      <button type="button" className="sync">
        <RefreshCw size={15} strokeWidth={2.5} />
        Sync Burp
      </button>
    </header>
  )
}

function Station({ stop, color }: { stop: Stop; color: string }) {
  return (
    <button
      type="button"
      className={`station${stop.active ? " active" : ""}`}
      style={{ "--node": color } as React.CSSProperties}
    >
      <span className="node" />
      {stop.method} {stop.path}
    </button>
  )
}

function Line({ line }: { line: TransitLine }) {
  return (
    <div className={`line${line.inScope ? "" : " out"}`}>
      <span className="spine" style={{ background: line.color }} />
      <div className="lname">
        {line.name}
        <span className="lcount">
          {line.inScope ? `${line.stops} stops` : "out of zone"}
        </span>
      </div>
    </div>
  )
}

function Rail() {
  return (
    <nav className="rail" aria-label="Functional areas">
      <div className="railhead">Network · lines by function</div>
      {LINES.map((line) => (
        <div key={line.key}>
          <Line line={line} />
          {line.samples.map((stop) => (
            <Station key={stop.path} stop={stop} color={line.color} />
          ))}
        </div>
      ))}
    </nav>
  )
}

// Tint double-quoted strings in a payload line.
function CodeLine({ text }: { text: string }) {
  const parts = text.split(/("(?:[^"\\]|\\.)*")/g)
  return (
    <div>
      {parts.map((part, i) =>
        part.startsWith('"') ? (
          <span key={`${i}-${part}`} className="str">
            {part}
          </span>
        ) : (
          <span key={`${i}-${part}`}>{part}</span>
        ),
      )}
    </div>
  )
}

function CodeBlock({
  startLine,
  headers,
  body,
}: {
  startLine?: string
  headers: [string, string][]
  body: string[]
}) {
  return (
    <div className="code">
      {startLine && <div className="dim">{startLine}</div>}
      {headers.map(([k, v]) => (
        <div key={k}>
          <span className="hk">{k}</span>: {v}
        </div>
      ))}
      <div>&nbsp;</div>
      {body.map((line, i) => (
        <CodeLine key={`${i}-${line}`} text={line} />
      ))}
    </div>
  )
}

function Inspector() {
  return (
    <section className="center" aria-label="Request inspector">
      <div className="insphead">
        <div className="routestrip" aria-hidden="true">
          <span className="rs-node on" />
          <span className="rs-seg" />
          <span className="rs-node" />
          <span className="rs-seg dim" />
          <span className="rs-node dim" />
        </div>
        <h1 className="rtitle">
          <span className="verb">{SELECTED.method}</span>
          {SELECTED.path}
        </h1>
        <div className="rsub">
          {SELECTED.line} line · stop {SELECTED.stop} of {SELECTED.stopCount} ·
          observed ×{SELECTED.observed}
        </div>
      </div>
      <div className="cols">
        <div className="pane">
          <div className="plab">Request</div>
          <CodeBlock
            startLine={SELECTED.request.startLine}
            headers={SELECTED.request.headers as [string, string][]}
            body={SELECTED.request.body}
          />
        </div>
        <div className="pane">
          <div className="plab">
            Response ·{" "}
            <span className="status-ok">{SELECTED.response.status}</span>
          </div>
          <CodeBlock
            headers={SELECTED.response.headers as [string, string][]}
            body={SELECTED.response.body}
          />
        </div>
      </div>
    </section>
  )
}

function Initial({ kind }: { kind: Note["kind"] }): ReactNode {
  return kind === "human" ? "Y" : "ai"
}

function NoteCard({ note }: { note: Note }) {
  return (
    <article className={`note ${note.kind}`}>
      <div className="nmeta">
        <span
          className={`av ${note.kind}`}
          style={{ fontSize: 9, fontWeight: 800 }}
        >
          <Initial kind={note.kind} />
        </span>
        <span className="who">{note.author}</span>
        <span className={`ntag ${note.kind}`}>
          {note.kind === "human" ? "note" : "suggestion"}
        </span>
        <span className="ntime">{note.time}</span>
      </div>
      <div className="ntext">{note.body}</div>
      {note.kind === "ai" && (
        <div className="nact">
          <button type="button" className="btn confirm">
            <Check size={13} strokeWidth={2.5} />
            Confirm
          </button>
          <button type="button" className="btn ghost">
            <X size={13} strokeWidth={2.5} />
            Dismiss
          </button>
        </div>
      )}
    </article>
  )
}

function Notes() {
  return (
    <aside className="notes" aria-label="Notes">
      <div className="nhead">
        <span>Notes · this stop</span>
        <button type="button" className="addnote" aria-label="Add note">
          <Plus size={15} strokeWidth={2.5} />
        </button>
      </div>
      {NOTES.map((note) => (
        <NoteCard key={note.author} note={note} />
      ))}
    </aside>
  )
}

export function Shell() {
  return (
    <div className="app">
      <Header />
      <div className="main">
        <Rail />
        <Inspector />
        <Notes />
      </div>
    </div>
  )
}
