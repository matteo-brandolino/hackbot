import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { ArrowLeft, Plus, RotateCcw, X } from "lucide-react"
import { type ReactNode, useState } from "react"
import { type FilterInput, type FilterPublic, FilterService } from "@/client"
import { errorMessage, filterQuery } from "@/lib/api"

/** One list of the filter. Every change is saved at once. */
function Entries({
  id,
  title,
  children,
  entries,
  defaults,
  prefix = "",
  placeholder,
  busy,
  problem,
  onChange,
}: {
  id: string
  title: string
  children: ReactNode
  entries: string[]
  defaults: string[]
  prefix?: string
  placeholder: string
  busy: boolean
  problem: string
  onChange: (entries: string[], onSaved?: () => void) => void
}) {
  const [text, setText] = useState("")
  const missing = defaults.filter((entry) => !entries.includes(entry))
  const typed = text.split(/[\s,]+/).filter(Boolean)

  return (
    <section className="entries" aria-labelledby={`${id}-title`}>
      <h2 id={`${id}-title`}>{title}</h2>
      <p className="lede">{children}</p>
      <form
        className="create-row"
        onSubmit={(event) => {
          event.preventDefault()
          if (typed.length) onChange([...typed, ...entries], () => setText(""))
        }}
      >
        <input
          className="field mono"
          aria-label={`Add to ${title.toLowerCase()}`}
          aria-invalid={!!problem || undefined}
          aria-describedby={problem ? `${id}-problem` : undefined}
          value={text}
          autoComplete="off"
          spellCheck={false}
          placeholder={placeholder}
          onChange={(event) => setText(event.target.value)}
        />
        <button
          type="submit"
          className="btn confirm large"
          disabled={!typed.length || busy}
        >
          <Plus size={15} strokeWidth={2.5} aria-hidden="true" />
          Add
        </button>
      </form>
      {problem && (
        <p className="problem" role="alert" id={`${id}-problem`}>
          {problem}
        </p>
      )}
      {entries.length ? (
        <ul>
          {entries.map((entry) => (
            <li key={entry}>
              {prefix}
              {entry}
              <button
                type="button"
                aria-label={`Remove ${entry}`}
                title="Remove"
                disabled={busy}
                onClick={() => onChange(entries.filter((e) => e !== entry))}
              >
                <X size={14} strokeWidth={2.25} />
              </button>
            </li>
          ))}
        </ul>
      ) : (
        <p className="none">Nothing here: none of this is left out.</p>
      )}
      {missing.length > 0 && (
        <button
          type="button"
          className="btn ghost"
          disabled={busy}
          onClick={() => onChange([...entries, ...missing])}
        >
          <RotateCcw size={13} strokeWidth={2.25} aria-hidden="true" />
          Put back {missing.length} default{missing.length === 1 ? "" : "s"}
        </button>
      )}
    </section>
  )
}

function Editor({
  projectId,
  filter,
}: {
  projectId: string
  filter: FilterPublic
}) {
  const queryClient = useQueryClient()
  const save = useMutation({
    mutationFn: async (body: FilterInput) =>
      (
        await FilterService.saveFilter({
          path: { project_id: projectId },
          body,
        })
      ).data,
    onSuccess: (saved) => {
      queryClient.setQueryData(filterQuery(projectId).queryKey, saved)
      for (const key of ["exchange", "exchanges", "map"])
        queryClient.invalidateQueries({
          queryKey: ["projects", projectId, key],
        })
    },
  })
  const { extensions, hosts } = filter
  const changed = save.variables?.hosts === hosts ? "extensions" : "hosts"
  const problem = (list: string) =>
    save.isError && changed === list ? errorMessage(save.error) : ""

  return (
    <>
      <Entries
        id="extensions"
        title="File extensions"
        entries={extensions}
        defaults={filter.default_extensions}
        prefix="."
        placeholder="pdf"
        busy={save.isPending}
        problem={problem("extensions")}
        onChange={(next, onSuccess) =>
          save.mutate({ extensions: next, hosts }, { onSuccess })
        }
      >
        Only for files that are read. A page or data behind a static name, such
        as <code>/account/x.css</code>, is always imported: it can be a cache
        deception. Scripts, source maps and SVG are not in the defaults, because
        they can hold endpoints and code.
      </Entries>
      <Entries
        id="hosts"
        title="Hosts"
        entries={hosts}
        defaults={filter.default_hosts}
        placeholder="cdn.example.com"
        busy={save.isPending}
        problem={problem("hosts")}
        onChange={(next, onSuccess) =>
          save.mutate({ extensions, hosts: next }, { onSuccess })
        }
      >
        Each one covers its subdomains too. A host that the confirmed scope
        names is imported anyway.
      </Entries>
    </>
  )
}

export function FilterEditor({ projectId }: { projectId: string }) {
  const { data: filter, error } = useQuery(filterQuery(projectId))
  return (
    <main className="page">
      <div className="page-in filter">
        <Link to="/projects/$projectId" params={{ projectId }} className="back">
          <ArrowLeft size={15} strokeWidth={2.25} aria-hidden="true" />
          Back to project
        </Link>
        <h1>Noise filter</h1>
        <p className="lede">
          A sync leaves this traffic in Burp. Changes apply at once: what is
          already in the project is hidden, never deleted, and what you take off
          the lists arrives with the next sync.
        </p>
        <p className="lede" aria-live="polite">
          {!!filter?.hidden &&
            `${filter.hidden.toLocaleString()} captured request${filter.hidden === 1 ? " is" : "s are"} hidden now by this filter or by the scope.`}
        </p>
        {error && (
          <p className="problem" role="alert">
            {errorMessage(error)}
          </p>
        )}
        {filter && <Editor projectId={projectId} filter={filter} />}
      </div>
    </main>
  )
}
