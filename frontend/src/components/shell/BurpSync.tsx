import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import {
  CircleCheck,
  Hourglass,
  Plug,
  RefreshCw,
  TriangleAlert,
  Unplug,
  X,
} from "lucide-react"
import { type ReactNode, useEffect, useState } from "react"
import { type BurpState, ExchangesService, type SyncResult } from "@/client"
import { burpQuery, errorMessage } from "@/lib/api"

const AUTO_SYNC_MS = 30_000

const STATES = {
  connected: { label: "Burp connected", icon: Plug },
  unreachable: { label: "Burp not reachable", icon: Unplug },
  error: { label: "Burp problem", icon: TriangleAlert },
} as const satisfies Record<BurpState, { label: string; icon: unknown }>

function BurpStatus() {
  const { data: burp, error } = useQuery(burpQuery)
  // Without an answer from our own backend nothing is known about Burp.
  if (!burp && !error) return null
  const state = burp && !error ? burp.state : "error"
  const { label, icon: Icon } = STATES[state]
  const viaMcp = !error && burp?.source === "mcp"
  return (
    <span
      className={`burp ${state}`}
      role="status"
      title={
        error
          ? errorMessage(error)
          : viaMcp
            ? "Long messages arrive cut. Load the HackBot Bridge extension in Burp to get them whole."
            : (burp?.detail ?? "Through the HackBot Bridge extension")
      }
    >
      <Icon size={15} strokeWidth={2.25} aria-hidden="true" />
      <span className="burp-label">
        {viaMcp ? "Burp via MCP, messages cut" : label}
      </span>
    </span>
  )
}

const requests = (count: number) =>
  `${count.toLocaleString()} request${count === 1 ? "" : "s"}`

/** What stayed in Burp, and why. */
function leftOut({ scope, host, asset }: SyncResult["left_out"]) {
  const noise = host + asset
  const why = [
    scope && `${scope.toLocaleString()} out of scope`,
    noise && `${noise.toLocaleString()} noise`,
  ].filter(Boolean)
  return why.length ? ` Left in Burp: ${why.join(", ")}.` : ""
}

function outcome(result: SyncResult) {
  const { received, added, completed, unreadable } = result
  const lost = unreadable
    ? ` ${requests(unreadable)} could not be read: update the MCP extension in Burp.`
    : ""
  if (!received)
    return "Burp's history is empty. Browse the target through Burp, then sync again."
  const done = [
    added && `${requests(added)} added.`,
    completed && `${requests(completed)} completed.`,
  ].filter(Boolean)
  return `${done.join(" ") || "Nothing new to import."}${leftOut(result.left_out)}${lost}`
}

/** The header of a project: its content, Burp's state, Sync and its outcome. */
export function BurpSync({
  projectId,
  children,
  end,
}: {
  projectId: string
  children: ReactNode
  /** What comes after Sync. */
  end?: ReactNode
}) {
  const queryClient = useQueryClient()
  const [auto, setAuto] = useState(false)
  const sync = useMutation({
    mutationFn: async (_: { quiet: boolean }) =>
      (await ExchangesService.sync({ path: { project_id: projectId } })).data,
    // Otherwise Burp would ask, or fail, again every 30 seconds.
    onError: () => setAuto(false),
    onSettled: (result, _error, { quiet }) => {
      queryClient.invalidateQueries({ queryKey: burpQuery.queryKey })
      if (quiet && result && !result.added && !result.completed) return
      // A sync can complete what was cut or still waiting for its response.
      queryClient.invalidateQueries({
        queryKey: ["projects", projectId, "exchange"],
      })
      queryClient.invalidateQueries({
        queryKey: ["projects", projectId, "map"],
      })
      return queryClient.invalidateQueries({
        queryKey: ["projects", projectId, "exchanges"],
      })
    },
  })

  const { data, reset, mutate, isPending } = sync
  const quiet = !!sync.variables?.quiet

  useEffect(() => {
    if (!auto || isPending) return
    const timer = setTimeout(() => mutate({ quiet: true }), AUTO_SYNC_MS)
    return () => clearTimeout(timer)
  }, [auto, isPending, mutate])

  // An automatic sync is silent, unless Burp is slow: it may be asking.
  const [slow, setSlow] = useState(false)
  useEffect(() => {
    if (!isPending) return
    const timer = setTimeout(() => setSlow(true), 3000)
    return () => {
      clearTimeout(timer)
      setSlow(false)
    }
  }, [isPending])

  const clean = !!data && !!data.received && !data.unreadable
  useEffect(() => {
    if (!clean) return
    const timer = setTimeout(reset, 10_000)
    return () => clearTimeout(timer)
  }, [clean, reset])

  return (
    <>
      <header className="hdr">
        {children}
        <BurpStatus />
        <label className="auto" title="Sync by itself every 30 seconds">
          <input
            type="checkbox"
            aria-label="Auto-sync every 30 seconds"
            checked={auto}
            onChange={(event) => {
              setAuto(event.target.checked)
              if (event.target.checked && !isPending) mutate({ quiet: false })
            }}
          />
          <span>Auto</span>
        </label>
        <button
          type="button"
          className="sync"
          disabled={isPending}
          aria-label="Sync from Burp"
          onClick={() => mutate({ quiet: false })}
        >
          <RefreshCw size={15} strokeWidth={2.5} aria-hidden="true" />
          <span className="sync-label">
            {isPending ? "Syncing…" : "Sync Burp"}
          </span>
        </button>
        {end}
      </header>
      <div className="notice-slot" aria-live="polite">
        {isPending && (!quiet || slow) && (
          <p className="notice waiting">
            <Hourglass size={15} strokeWidth={2.25} aria-hidden="true" />
            <span>
              Waiting for Burp. If it asks to share the HTTP history, answer in
              Burp: “Always Allow” skips the question next time.
            </span>
          </p>
        )}
        {((data && !quiet) || sync.isError) && !isPending && (
          <p className={`notice ${sync.isError ? "failed" : "done"}`}>
            {sync.isError ? (
              <TriangleAlert size={15} strokeWidth={2.25} aria-hidden="true" />
            ) : (
              <CircleCheck size={15} strokeWidth={2.25} aria-hidden="true" />
            )}
            <span>
              {data ? outcome(data) : errorMessage(sync.error)}
              {sync.isError && quiet && " Auto-sync is now off."}
            </span>
            <button
              type="button"
              className="iconbtn"
              aria-label="Dismiss"
              onClick={reset}
            >
              <X size={15} strokeWidth={2.25} />
            </button>
          </p>
        )}
      </div>
    </>
  )
}
