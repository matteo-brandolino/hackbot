import {
  useInfiniteQuery,
  useMutation,
  useQuery,
  useQueryClient,
} from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { Pencil, RotateCcw, Trash2 } from "lucide-react"
import { type FormEvent, useState } from "react"
import {
  type EndpointDetail,
  type EndpointUpdate,
  MapService,
  type ParameterPlace,
} from "@/client"
import { ExchangeRow } from "@/components/exchanges/ExchangeList"
import {
  endpointQuery,
  errorMessage,
  exchangesQuery,
  mapQuery,
} from "@/lib/api"
import { RouteStrip } from "./RouteStrip"
import { ScopeMark } from "./ScopeMark"

const PLACES: Record<ParameterPlace, string> = {
  path: "Path",
  query: "Query",
  body: "Body",
}

function Parameters({ endpoint }: { endpoint: EndpointDetail }) {
  if (!endpoint.parameters.length)
    return <p className="quiet">None seen in its latest requests.</p>
  return (
    <table className="params">
      <thead>
        <tr>
          <th scope="col">Name</th>
          <th scope="col">In</th>
          <th scope="col">Seen values</th>
        </tr>
      </thead>
      <tbody>
        {endpoint.parameters.map(({ place, name, values }) => (
          <tr key={`${place} ${name}`}>
            <th scope="row">{name}</th>
            <td>{PLACES[place]}</td>
            <td className="values">
              {values.map((value) => (
                <code key={value}>{value || "(empty)"}</code>
              ))}
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  )
}

function Requests({
  projectId,
  endpointId,
}: {
  projectId: string
  endpointId: string
}) {
  const list = useInfiniteQuery(
    exchangesQuery(projectId, { endpoint_id: endpointId }),
  )
  if (list.isError) return <p className="problem">{errorMessage(list.error)}</p>
  const pages = list.data?.pages
  if (!pages) return null
  if (!pages[0].count)
    return (
      <p className="quiet">
        No request captured yet. The next sync brings here those that match.
      </p>
    )
  return (
    <>
      <ul className="rolled">
        {pages.flatMap((page) =>
          page.data.map((exchange) => (
            <ExchangeRow
              key={exchange.id}
              projectId={projectId}
              exchange={exchange}
            />
          )),
        )}
      </ul>
      {list.hasNextPage && (
        <button
          type="button"
          className="btn ghost"
          disabled={list.isFetchingNextPage}
          onClick={() => list.fetchNextPage()}
        >
          {list.isFetchingNextPage ? "Loading…" : "Show older requests"}
        </button>
      )}
    </>
  )
}

function PathForm({
  path,
  pending,
  onSave,
  onClose,
}: {
  path: string
  pending: boolean
  onSave: (path: string) => void
  onClose: () => void
}) {
  const [value, setValue] = useState(path)
  const submit = (event: FormEvent) => {
    event.preventDefault()
    onSave(value)
  }
  return (
    <form
      className="pathform"
      onSubmit={submit}
      onKeyDown={(event) => event.key === "Escape" && onClose()}
    >
      <label htmlFor="endpoint-path">
        Path. Put a variable part in braces, as in{" "}
        <code>/users/{"{name}"}</code>: every request that matches comes here.
      </label>
      <div className="create-row">
        <input
          id="endpoint-path"
          className="field mono"
          value={value}
          autoComplete="off"
          spellCheck={false}
          // biome-ignore lint/a11y/noAutofocus: the hunter just opened this form
          autoFocus
          onChange={(event) => setValue(event.target.value)}
        />
        <button
          type="submit"
          className="btn confirm large"
          disabled={pending || !value.trim() || value === path}
        >
          Save path
        </button>
        <button type="button" className="btn ghost large" onClick={onClose}>
          Cancel
        </button>
      </div>
    </form>
  )
}

/** One logical endpoint: what it takes, and the requests behind it. */
export function EndpointView({
  projectId,
  endpointId,
}: {
  projectId: string
  endpointId: string
}) {
  const queryClient = useQueryClient()
  const [editing, setEditing] = useState(false)
  const query = endpointQuery(projectId, endpointId)
  const { data: endpoint, error } = useQuery(query)
  const { data: map } = useQuery(mapQuery(projectId))
  const update = useMutation({
    mutationFn: async (body: EndpointUpdate) =>
      (
        await MapService.updateEndpoint({
          path: { project_id: projectId, endpoint_id: endpointId },
          body,
        })
      ).data,
    onSuccess: (saved) => {
      queryClient.setQueryData(query.queryKey, saved)
      setEditing(false)
      for (const key of ["map", "exchange", "exchanges"])
        queryClient.invalidateQueries({
          queryKey: ["projects", projectId, key],
        })
    },
  })

  if (error) {
    return (
      <main className="center home">
        <div className="home-in">
          <h1>This endpoint can't be opened</h1>
          <p className="lede">
            It may have become part of another one, or lost its requests to the
            filter. ({errorMessage(error)})
          </p>
        </div>
      </main>
    )
  }
  if (!endpoint) return <main className="center" aria-busy="true" />

  return (
    <main className="center">
      <div className="insphead">
        <RouteStrip projectId={projectId} endpointId={endpointId} />
        <Link
          to="/projects/$projectId"
          params={{ projectId }}
          className="back narrow-only"
        >
          Back to the map
        </Link>
        {editing ? (
          <PathForm
            path={endpoint.path}
            pending={update.isPending}
            onSave={(path) => update.mutate({ path })}
            onClose={() => {
              setEditing(false)
              update.reset()
            }}
          />
        ) : (
          <h1 className="rtitle">
            {endpoint.methods.map((method) => (
              <span key={method} className="verb">
                {method}
              </span>
            ))}
            <span className="rpath" title={endpoint.path}>
              {endpoint.path}
            </span>
          </h1>
        )}
        {update.isError && (
          <p className="problem" role="alert">
            {errorMessage(update.error)}
          </p>
        )}
        <p className="rsub">
          <ScopeMark scope={endpoint.scope} />
          <span>{endpoint.host || "unknown host"}</span>
          <span>
            captured {endpoint.hits.toLocaleString()} time
            {endpoint.hits === 1 ? "" : "s"}
          </span>
        </p>
        <div className="endact">
          {endpoint.removed ? (
            <>
              <span>Removed from the map.</span>
              <button
                type="button"
                className="btn confirm"
                disabled={update.isPending}
                onClick={() => update.mutate({ removed: false })}
              >
                <RotateCcw size={13} strokeWidth={2.25} aria-hidden="true" />
                Restore
              </button>
            </>
          ) : (
            <>
              <label>
                Area
                <select
                  className="field"
                  value={endpoint.area_id ?? ""}
                  disabled={update.isPending}
                  onChange={(event) =>
                    update.mutate({ area_id: event.target.value })
                  }
                >
                  {!endpoint.area_id && <option value="">No area</option>}
                  {map?.areas.map((area) => (
                    <option key={area.id} value={area.id}>
                      {area.name}
                      {map.areas.some(
                        (a) => a.id !== area.id && a.name === area.name,
                      ) && ` (${area.host ?? "by hand"})`}
                    </option>
                  ))}
                </select>
              </label>
              <button
                type="button"
                className="btn ghost"
                disabled={editing}
                onClick={() => setEditing(true)}
              >
                <Pencil size={13} strokeWidth={2.25} aria-hidden="true" />
                Edit path
              </button>
              <button
                type="button"
                className="btn ghost"
                title="Its requests are kept, and it can be restored"
                disabled={update.isPending}
                onClick={() => update.mutate({ removed: true })}
              >
                <Trash2 size={13} strokeWidth={2.25} aria-hidden="true" />
                Remove from map
              </button>
            </>
          )}
        </div>
      </div>
      <div className="endbody">
        <section>
          <h2>Parameters</h2>
          <Parameters endpoint={endpoint} />
        </section>
        <section>
          <h2>Requests</h2>
          <Requests projectId={projectId} endpointId={endpointId} />
        </section>
      </div>
    </main>
  )
}
