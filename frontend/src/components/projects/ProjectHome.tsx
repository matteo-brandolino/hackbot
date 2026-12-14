import { useQuery } from "@tanstack/react-query"
import { Link } from "@tanstack/react-router"
import { CLASSIFICATIONS } from "@/components/scope/classification"
import { ScopeCheck } from "@/components/scope/ScopeCheck"
import { errorMessage, projectQuery, scopeQuery } from "@/lib/api"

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

export function ProjectHome({ projectId }: { projectId: string }) {
  const { data: project, error } = useQuery(projectQuery(projectId))

  if (error) {
    return (
      <main className="page">
        <div className="page-in">
          <h1>This project can't be opened</h1>
          <p className="lede">{errorMessage(error)}</p>
          <Link to="/" className="btn confirm large">
            See all projects
          </Link>
        </div>
      </main>
    )
  }

  return (
    <div className="main">
      <nav className="rail" aria-label="Functional areas">
        <div className="railhead">Network · lines by function</div>
        <p className="vacant">
          No lines yet. The app's functional areas will run down this side once
          there is Burp traffic to map.
        </p>
      </nav>
      <main className="center home">
        <div className="home-in">
          <h1>{project?.name ?? " "}</h1>
          <ScopeSummary projectId={projectId} />
        </div>
      </main>
      <aside className="notes" aria-label="Notes">
        <div className="nhead">Notes</div>
        <p className="vacant">
          Notes attach to lines, stops and requests. There is nothing to attach
          one to yet.
        </p>
      </aside>
    </div>
  )
}
