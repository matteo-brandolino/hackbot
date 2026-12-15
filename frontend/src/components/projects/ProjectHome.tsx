import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { CLASSIFICATIONS } from "@/components/scope/classification"
import { ScopeCheck } from "@/components/scope/ScopeCheck"
import { errorMessage, filterQuery, projectQuery, scopeQuery } from "@/lib/api"

function ScopeSummary({ projectId }: { projectId: string }) {
  const { data: scope, error } = useQuery(scopeQuery(projectId))
  if (error) {
    return (
      <p className="problem" role="alert">
        {errorMessage(error)}
      </p>
    )
  }
  if (!scope) return null

  if (!scope.confirmed_at) {
    return (
      <section className="block">
        <h2>No scope defined</h2>
        <p>
          Nothing will be marked in or out of scope. That's fine for a practice
          lab. For a bug bounty program, add its rules before you start testing.
        </p>
        <Link
          to="/projects/$projectId/scope"
          params={{ projectId }}
          className="btn confirm large"
        >
          Add scope
        </Link>
      </section>
    )
  }

  return (
    <section className="block">
      <div className="block-head">
        <h2>Scope</h2>
        <Link
          to="/projects/$projectId/scope"
          params={{ projectId }}
          className="btn ghost"
        >
          Edit scope
        </Link>
      </div>
      <ScopeCheck projectId={projectId} />
      <div className="groups">
        {CLASSIFICATIONS.map(({ value, label, icon: Icon }) => {
          const rules = scope.rules.filter((r) => r.classification === value)
          if (!rules.length) return null
          return (
            <div key={value} className={`group ${value}`}>
              <h3>
                <Icon size={15} strokeWidth={2.25} aria-hidden="true" />
                {label}
              </h3>
              <ul>
                {rules.map((rule) => (
                  <li key={rule.pattern}>{rule.pattern}</li>
                ))}
              </ul>
            </div>
          )
        })}
      </div>
    </section>
  )
}

const count = (n: number, what: string) =>
  `${n.toLocaleString()} ${what}${n === 1 ? "" : "s"}`

function FilterSummary({ projectId }: { projectId: string }) {
  const { data: filter } = useQuery(filterQuery(projectId))
  if (!filter) return null
  const { extensions, hosts } = filter
  return (
    <section className="block">
      <div className="block-head">
        <h2>Noise filter</h2>
        <Link
          to="/projects/$projectId/filter"
          params={{ projectId }}
          className="btn ghost"
        >
          Edit filter
        </Link>
      </div>
      <p>
        A sync leaves in Burp the files with{" "}
        {count(extensions.length, "extension")} and the traffic of{" "}
        {count(hosts.length, "host")}.
      </p>
    </section>
  )
}

export function ProjectHome({ projectId }: { projectId: string }) {
  const { data: project } = useQuery(projectQuery(projectId))
  return (
    <main className="center home">
      <div className="home-in">
        <h1>{project?.name ?? "\u00a0"}</h1>
        <ScopeSummary projectId={projectId} />
        <FilterSummary projectId={projectId} />
      </div>
    </main>
  )
}
