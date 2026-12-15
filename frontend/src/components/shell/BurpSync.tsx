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
import { type ReactNode, useEffect } from "react"
import { type BurpState, ExchangesService, type SyncResult } from "@/client"
import { burpQuery, errorMessage, exchangesQuery } from "@/lib/api"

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

function outcome({ received, added, completed, unreadable }: SyncResult) {
  const lost = unreadable
    ? ` ${requests(unreadable)} could not be read: update the MCP extension in Burp.`
    : ""
  if (!received)
    return "Burp's history is empty. Browse the target through Burp, then sync again."
  const done = [
    added && `${requests(added)} added.`,
    completed && `${requests(completed)} completed.`,
  ].filter(Boolean)
  return `${done.join(" ") || "Nothing new in Burp."}${lost}`
}

/** The header of a project: its content, Burp's state, Sync and its outcome. */
export function BurpSync({
  projectId,
  children,
}: {
  projectId: string
  children: ReactNode
}) {
  const queryClient = useQueryClient()
  const sync = useMutation({
    mutationFn: async () =>
      (await ExchangesService.sync({ path: { project_id: projectId } })).data,
    onSettled: () => {
      queryClient.invalidateQueries({ queryKey: burpQuery.queryKey })
      // A sync can complete what was cut or still waiting for its response.
      queryClient.invalidateQueries({
        queryKey: ["projects", projectId, "exchange"],
      })
      return queryClient.invalidateQueries({
        queryKey: exchangesQuery(projectId).queryKey,
      })
    },
  })

  const { data, reset } = sync
  const clean = !!data && !!data.received && !data.unreadable
  useEffect(() => {
    if (!clean) return
    const timer = setTimeout(reset, 6000)
    return () => clearTimeout(timer)
  }, [clean, reset])

  return (
    <>
      <header className="hdr">
        {children}
        <BurpStatus />
        <button
          type="button"
          className="sync"
          disabled={sync.isPending}
          aria-label="Sync from Burp"
          onClick={() => sync.mutate()}
        >
          <RefreshCw size={15} strokeWidth={2.5} aria-hidden="true" />
          <span className="sync-label">
            {sync.isPending ? "Syncing…" : "Sync Burp"}
          </span>
        </button>
      </header>
      <div className="notice-slot" aria-live="polite">
        {sync.isPending && (
          <p className="notice waiting">
            <Hourglass size={15} strokeWidth={2.25} aria-hidden="true" />
            <span>
              Waiting for Burp. If it asks to share the HTTP history, answer in
              Burp: “Always Allow” skips the question next time.
            </span>
          </p>
        )}
        {(data || sync.isError) && !sync.isPending && (
          <p className={`notice ${sync.isError ? "failed" : "done"}`}>
            {sync.isError ? (
              <TriangleAlert size={15} strokeWidth={2.25} aria-hidden="true" />
            ) : (
              <CircleCheck size={15} strokeWidth={2.25} aria-hidden="true" />
            )}
            <span>{data ? outcome(data) : errorMessage(sync.error)}</span>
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
