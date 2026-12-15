import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { isCancel } from "axios"
import { Check, Sparkles } from "lucide-react"
import { useEffect, useRef, useState } from "react"
import {
  type EndpointSummary,
  type SuggestionsPublic,
  type SuggestionsReview,
  SuggestionsService,
} from "@/client"
import { Seconds } from "@/components/shell/Seconds"
import { errorMessage, suggestionsQuery } from "@/lib/api"

type Group = {
  /** The name the AI gave: it identifies the group while the hunter edits. */
  key: string
  name: string
  existing: boolean
  endpoints: EndpointSummary[]
}

function Proposal({
  group,
  groups,
  busy,
  onRename,
  onMove,
  onReview,
}: {
  group: Group
  groups: Group[]
  busy: boolean
  onRename: (name: string) => void
  /** To another proposal; null leaves the endpoint where it is on the map. */
  onMove: (endpointId: string, to: string | null) => void
  onReview: (body: SuggestionsReview) => void
}) {
  const ids = group.endpoints.map((endpoint) => endpoint.id)
  const name = group.name.trim()
  return (
    <section className="proposal" aria-label={`Suggested area ${group.key}`}>
      <div className="proposal-head">
        <input
          className="field"
          aria-label={`Name of the area suggested as ${group.key}`}
          value={group.name}
          maxLength={120}
          autoComplete="off"
          onChange={(event) => onRename(event.target.value)}
        />
        <button
          type="button"
          className="btn confirm"
          disabled={busy || !name || !ids.length}
          onClick={() => onReview({ accept: [{ name, endpoint_ids: ids }] })}
        >
          <Check size={13} strokeWidth={2.5} aria-hidden="true" />
          Accept
        </button>
        <button
          type="button"
          className="btn ghost"
          disabled={busy || !ids.length}
          onClick={() => onReview({ dismiss: ids })}
        >
          Dismiss
        </button>
      </div>
      {group.existing && name === group.key && (
        <p>Joins the area you already have with this name.</p>
      )}
      {group.endpoints.length ? (
        <ul>
          {group.endpoints.map((endpoint) => (
            <li key={endpoint.id}>
              <span className="stop-verbs">{endpoint.methods.join(" ")}</span>
              <Link
                to="/projects/$projectId/endpoints/$endpointId"
                params={(current) => ({
                  projectId: current.projectId ?? "",
                  endpointId: endpoint.id,
                })}
                title={`${endpoint.host}${endpoint.path}`}
              >
                {endpoint.path}
              </Link>
              <select
                className="field"
                aria-label={`Area for ${endpoint.path}`}
                value={group.key}
                disabled={busy}
                onChange={(event) =>
                  onMove(endpoint.id, event.target.value || null)
                }
              >
                {groups.map((g) => (
                  <option key={g.key} value={g.key}>
                    {g.name || g.key}
                  </option>
                ))}
                <option value="">Leave where it is</option>
              </select>
            </li>
          ))}
        </ul>
      ) : (
        <p>You moved all its endpoints elsewhere.</p>
      )}
    </section>
  )
}

/** Areas the AI proposes. Nothing reaches the map without a decision. */
export function Suggestions({ projectId }: { projectId: string }) {
  const queryClient = useQueryClient()
  const query = suggestionsQuery(projectId)
  const { data, error } = useQuery(query)
  const [names, setNames] = useState<Record<string, string>>({})
  const [moved, setMoved] = useState<Record<string, string>>({})
  const abort = useRef<AbortController>(null)
  const path = { project_id: projectId }

  const store = (saved: SuggestionsPublic) => {
    queryClient.setQueryData(query.queryKey, saved)
    for (const key of ["map", "exchange"])
      queryClient.invalidateQueries({ queryKey: ["projects", projectId, key] })
  }
  const ask = useMutation({
    mutationFn: async () => {
      abort.current = new AbortController()
      return (
        await SuggestionsService.suggest({ path, signal: abort.current.signal })
      ).data
    },
    onSuccess: (found) => {
      setNames({})
      setMoved({})
      store(found)
    },
    // Part of the answer may have been saved before the failure.
    onError: () => queryClient.invalidateQueries({ queryKey: query.queryKey }),
  })
  const review = useMutation({
    mutationFn: async (body: SuggestionsReview) =>
      (await SuggestionsService.review({ path, body })).data,
    onSuccess: store,
  })
  useEffect(() => () => abort.current?.abort(), [])

  const groups: Group[] = (data?.areas ?? []).map((area) => ({
    key: area.name,
    name: names[area.name] ?? area.name,
    existing: area.existing,
    endpoints: [],
  }))
  for (const area of data?.areas ?? [])
    for (const endpoint of area.endpoints) {
      const key = moved[endpoint.id] ?? area.name
      const group =
        groups.find((g) => g.key === key) ??
        groups.find((g) => g.key === area.name)
      group?.endpoints.push(endpoint)
    }
  const usable = groups.filter((g) => g.endpoints.length && g.name.trim())
  const busy = ask.isPending || review.isPending
  const failure =
    error ?? review.error ?? (isCancel(ask.error) ? null : ask.error)
  const unanswered =
    ask.isSuccess && !review.isSuccess && !groups.length && !ask.isPending

  return (
    <main className="center home">
      <div className="insphead narrow-only">
        <Link to="/projects/$projectId" params={{ projectId }} className="back">
          Back to the map
        </Link>
      </div>
      <div className="home-in suggestions">
        <h1>Suggested areas</h1>
        <p className="lede">
          Your local AI groups the endpoints by what they are for. It reads
          methods, addresses and parameter names, never their values. The map
          changes only when you accept, and what you named or placed yourself is
          left alone.
        </p>
        <div className="ask">
          {ask.isPending ? (
            <>
              <p role="status">
                Your local AI is reading the endpoints… <Seconds />
              </p>
              <button
                type="button"
                className="btn ghost large"
                onClick={() => abort.current?.abort()}
              >
                Stop
              </button>
            </>
          ) : (
            <>
              <button
                type="button"
                className={`btn large ${groups.length ? "ghost" : "confirm"}`}
                disabled={busy}
                onClick={() => {
                  review.reset()
                  ask.mutate()
                }}
              >
                <Sparkles size={15} strokeWidth={2.25} aria-hidden="true" />
                {groups.length ? "Suggest again" : "Suggest areas"}
              </button>
              {usable.length > 1 && (
                <button
                  type="button"
                  className="btn confirm large"
                  disabled={busy}
                  onClick={() =>
                    review.mutate({
                      accept: usable.map((g) => ({
                        name: g.name.trim(),
                        endpoint_ids: g.endpoints.map((e) => e.id),
                      })),
                    })
                  }
                >
                  <Check size={15} strokeWidth={2.5} aria-hidden="true" />
                  Accept all {usable.length}
                </button>
              )}
            </>
          )}
        </div>
        {failure && (
          <p className="problem" role="alert">
            {errorMessage(failure)} The map works without it.{" "}
            <Link to="/settings">AI settings</Link>
          </p>
        )}
        {unanswered && (
          <p role="status">
            The AI found no clear area for these endpoints. You can group them
            by hand on the map.
          </p>
        )}
        {groups.map((group) => (
          <Proposal
            key={group.key}
            group={group}
            groups={groups}
            busy={busy}
            onRename={(name) => setNames({ ...names, [group.key]: name })}
            onMove={(id, to) =>
              to === null
                ? review.mutate({ dismiss: [id] })
                : setMoved({ ...moved, [id]: to })
            }
            onReview={(body) => review.mutate(body)}
          />
        ))}
      </div>
    </main>
  )
}
