import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, useNavigate, useParams } from "@tanstack/react-router"
import {
  Ban,
  ChevronDown,
  Pencil,
  Plus,
  ShieldAlert,
  Sparkles,
  StickyNote,
} from "lucide-react"
import { type CSSProperties, type ReactNode, useState } from "react"
import { type EndpointSummary, type MapPublic, MapService } from "@/client"
import { Vacant } from "@/components/exchanges/ExchangeList"
import { NoteCount } from "@/components/notes/NoteCount"
import {
  errorMessage,
  exchangeQuery,
  mapQuery,
  suggestionsQuery,
} from "@/lib/api"
import { HostName } from "./HostName"
import { type Line, linesOf, stops } from "./lines"

export function Station({
  projectId,
  endpoint,
  here,
}: {
  projectId: string
  endpoint: EndpointSummary
  here: boolean
}) {
  const out = endpoint.scope === "out_of_scope"
  return (
    <li>
      <Link
        to="/projects/$projectId/endpoints/$endpointId"
        params={{ projectId, endpointId: endpoint.id }}
        className={`stop${here ? " here" : ""}${out ? " out" : ""}`}
        title={`${endpoint.methods.join(", ")} ${endpoint.host}${endpoint.path}`}
      >
        <span className="stop-path">
          <bdi>{endpoint.path}</bdi>
        </span>
        <NoteCount count={endpoint.notes} />
        <span className="stop-verbs">{endpoint.methods.join(" ")}</span>
        {out && <Ban size={12} role="img" aria-label="Out of scope" />}
        {endpoint.scope === "mixed" && (
          <ShieldAlert size={12} role="img" aria-label="Partly in scope" />
        )}
      </Link>
    </li>
  )
}

/** A one-field form that replaces the button that opened it. */
function NameForm({
  label,
  initial = "",
  action,
  pending,
  problem,
  onSubmit,
  onClose,
  children,
}: {
  label: string
  initial?: string
  action: string
  pending: boolean
  problem?: string
  onSubmit: (value: string) => void
  onClose: () => void
  children?: ReactNode
}) {
  const [value, setValue] = useState(initial)
  return (
    <form
      className="nameform"
      onSubmit={(event) => {
        event.preventDefault()
        if (value.trim()) onSubmit(value)
      }}
      onKeyDown={(event) => event.key === "Escape" && onClose()}
    >
      <input
        className="field"
        aria-label={label}
        placeholder={label}
        value={value}
        maxLength={120}
        autoComplete="off"
        // biome-ignore lint/a11y/noAutofocus: the hunter just opened this form
        autoFocus
        onChange={(event) => setValue(event.target.value)}
      />
      {problem && (
        <p className="problem" role="alert">
          {problem}
        </p>
      )}
      <div className="nameform-act">
        <button
          type="submit"
          className="btn confirm"
          disabled={!value.trim() || pending}
        >
          {action}
        </button>
        <button type="button" className="btn ghost" onClick={onClose}>
          Cancel
        </button>
        {children}
      </div>
    </form>
  )
}

function useMapMutation(
  projectId: string,
  change: (name: string) => Promise<{ data: MapPublic }>,
  onDone: () => void,
) {
  const queryClient = useQueryClient()
  return useMutation({
    mutationFn: async (name: string) => (await change(name)).data,
    onSuccess: (map) => {
      queryClient.setQueryData(mapQuery(projectId).queryKey, map)
      queryClient.invalidateQueries({ queryKey: mapQuery(projectId).queryKey })
      onDone()
    },
  })
}

function AreaLine({
  projectId,
  line,
  showHost,
  open,
  current,
}: {
  projectId: string
  line: Line
  showHost: boolean
  /** Set while searching: every match is visible. */
  open: boolean
  current?: string
}) {
  const [choice, setChoice] = useState<boolean>()
  const folded =
    choice ?? (line.static && !line.endpoints.some((e) => e.id === current))
  const [editing, setEditing] = useState(false)
  const path = { project_id: projectId, area_id: line.id ?? "" }
  const done = () => setEditing(false)
  const rename = useMapMutation(
    projectId,
    (name) => MapService.renameArea({ path, body: { name } }),
    done,
  )
  const remove = useMapMutation(
    projectId,
    () => MapService.deleteArea({ path }),
    done,
  )
  const error = rename.error ?? remove.error
  const expanded = open || !folded
  const out =
    line.endpoints.length > 0 &&
    line.endpoints.every((e) => e.scope === "out_of_scope")

  return (
    <section
      className={`area${out ? " out" : ""}`}
      style={{ "--line": line.colour } as CSSProperties}
    >
      {editing ? (
        <NameForm
          label="Area name"
          initial={line.name}
          action="Rename"
          pending={rename.isPending || remove.isPending}
          problem={error ? errorMessage(error) : undefined}
          onSubmit={(name) => rename.mutate(name)}
          onClose={done}
        >
          <button
            type="button"
            className="btn danger"
            title="Its endpoints stay on the map, in no area"
            disabled={remove.isPending}
            onClick={() => remove.mutate("")}
          >
            Delete area
          </button>
        </NameForm>
      ) : (
        <h2 className="area-head">
          <button
            type="button"
            className="area-name"
            aria-expanded={expanded}
            onClick={() => setChoice(!folded)}
          >
            <span className="area-title">
              {line.name === line.host ? (
                <HostName host={line.host} />
              ) : (
                line.name
              )}
              {showHost && line.host && line.host !== line.name && (
                <small>
                  <HostName host={line.host} />
                </small>
              )}
            </span>
            <span className="area-count" title={stops(line.endpoints.length)}>
              {out ? "out of scope" : line.endpoints.length}
              {!out && <span className="sr"> stops</span>}
            </span>
            <ChevronDown size={14} strokeWidth={2.25} aria-hidden="true" />
          </button>
          {line.id && (
            <Link
              to="/projects/$projectId/areas/$areaId"
              params={{ projectId, areaId: line.id }}
              className="iconbtn areanotes"
              aria-label={`Notes on area ${line.name}${line.notes ? `: ${line.notes}` : ""}`}
              title="Area and its notes"
            >
              <StickyNote size={13} strokeWidth={2.25} aria-hidden="true" />
              {line.notes > 0 && <span>{line.notes}</span>}
            </Link>
          )}
          {line.id && (
            <button
              type="button"
              className="iconbtn"
              aria-label={`Edit area ${line.name}`}
              title="Rename or delete"
              onClick={() => setEditing(true)}
            >
              <Pencil size={13} strokeWidth={2.25} />
            </button>
          )}
        </h2>
      )}
      {expanded && (
        <ul>
          {line.endpoints.map((endpoint) => (
            <Station
              key={endpoint.id}
              projectId={projectId}
              endpoint={endpoint}
              here={endpoint.id === current}
            />
          ))}
        </ul>
      )}
    </section>
  )
}

function Additions({ projectId }: { projectId: string }) {
  const [adding, setAdding] = useState<"area" | "endpoint">()
  const queryClient = useQueryClient()
  const navigate = useNavigate()
  const close = () => setAdding(undefined)
  const area = useMapMutation(
    projectId,
    (name) =>
      MapService.createArea({
        path: { project_id: projectId },
        body: { name },
      }),
    close,
  )
  const endpoint = useMutation({
    mutationFn: async (text: string) => {
      const url = text.trim().replace(/^https?:\/\//i, "")
      const slash = url.indexOf("/")
      const body =
        slash < 0
          ? { host: url, path: "/" }
          : { host: url.slice(0, slash), path: url.slice(slash) }
      return (
        await MapService.createEndpoint({
          path: { project_id: projectId },
          body,
        })
      ).data
    },
    onSuccess: ({ id }) => {
      close()
      queryClient.invalidateQueries({ queryKey: mapQuery(projectId).queryKey })
      navigate({
        to: "/projects/$projectId/endpoints/$endpointId",
        params: { projectId, endpointId: id },
      })
    },
  })

  if (adding) {
    const isArea = adding === "area"
    const { isPending, error, mutate } = isArea ? area : endpoint
    return (
      <div className="additions">
        <NameForm
          key={adding}
          label={isArea ? "Area name" : "shop.example.com/users/{id}"}
          action={isArea ? "Create area" : "Add endpoint"}
          pending={isPending}
          problem={error ? errorMessage(error) : undefined}
          onSubmit={(value) => mutate(value)}
          onClose={() => {
            area.reset()
            endpoint.reset()
            close()
          }}
        />
      </div>
    )
  }
  return (
    <div className="additions">
      <button
        type="button"
        className="btn ghost"
        onClick={() => setAdding("area")}
      >
        <Plus size={13} strokeWidth={2.5} aria-hidden="true" />
        Area
      </button>
      <button
        type="button"
        className="btn ghost"
        onClick={() => setAdding("endpoint")}
      >
        <Plus size={13} strokeWidth={2.5} aria-hidden="true" />
        Endpoint
      </button>
    </div>
  )
}

/** The way to the AI's proposals; says how many wait for a decision. */
function SuggestionsLink({ projectId }: { projectId: string }) {
  const { data } = useQuery(suggestionsQuery(projectId))
  const waiting = data?.areas.length ?? 0
  return (
    <Link
      to="/projects/$projectId/suggestions"
      params={{ projectId }}
      className={`ailink${waiting ? " waiting" : ""}`}
    >
      <Sparkles size={14} strokeWidth={2.25} aria-hidden="true" />
      {waiting
        ? `${waiting} area${waiting === 1 ? "" : "s"} suggested by AI`
        : "Suggest areas with AI"}
    </Link>
  )
}

/** The endpoint on screen, or the one the open request belongs to. */
function useCurrentEndpoint(projectId: string) {
  const { endpointId, exchangeId } = useParams({ strict: false })
  const { data: exchange } = useQuery({
    ...exchangeQuery(projectId, exchangeId ?? ""),
    enabled: !!exchangeId,
  })
  return endpointId ?? exchange?.endpoint_id ?? undefined
}

/** Functional areas as transit lines, endpoints as their stops. */
export function AppMap({ projectId }: { projectId: string }) {
  const { data: map, error } = useQuery(mapQuery(projectId))
  const [search, setSearch] = useState("")
  const current = useCurrentEndpoint(projectId)

  if (error) {
    return (
      <p className="vacant problem" role="alert">
        {errorMessage(error)}
      </p>
    )
  }
  if (!map) {
    return (
      <div className="skeleton" role="status" aria-label="Loading the map">
        <span />
        <span />
        <span />
      </div>
    )
  }
  const lines = linesOf(map)
  if (!lines.length && !map.removed.length) {
    return (
      <>
        <Vacant />
        <Additions projectId={projectId} />
      </>
    )
  }

  const words = search.toLowerCase().split(/\s+/).filter(Boolean)
  const found = words.length
    ? lines
        .map((line) => ({
          ...line,
          endpoints: line.endpoints.filter((e) => {
            const text =
              `${line.name} ${e.methods.join(" ")} ${e.host}${e.path}`.toLowerCase()
            return words.every((word) => text.includes(word))
          }),
        }))
        .filter((line) => line.endpoints.length)
    : lines
  const hosts = new Set(
    lines.flatMap((line) => line.endpoints.map((e) => e.host)),
  )

  return (
    <>
      <input
        type="search"
        className="field find"
        aria-label="Find an endpoint"
        placeholder="Find an endpoint"
        value={search}
        autoComplete="off"
        spellCheck={false}
        onChange={(event) => setSearch(event.target.value)}
      />
      <SuggestionsLink projectId={projectId} />
      {found.map((line) => (
        <AreaLine
          key={line.id ?? "loose"}
          projectId={projectId}
          line={line}
          showHost={hosts.size > 1}
          open={words.length > 0}
          current={current}
        />
      ))}
      {!found.length && words.length > 0 && (
        <p className="vacant">No endpoint matches.</p>
      )}
      {!words.length && <Additions projectId={projectId} />}
      {!words.length && map.removed.length > 0 && (
        <details className="removed">
          <summary>{map.removed.length} removed</summary>
          <ul>
            {map.removed.map((endpoint) => (
              <li key={endpoint.id}>
                <Link
                  to="/projects/$projectId/endpoints/$endpointId"
                  params={{ projectId, endpointId: endpoint.id }}
                  title="Open it to restore it"
                >
                  {endpoint.path}
                </Link>
              </li>
            ))}
          </ul>
        </details>
      )}
    </>
  )
}
