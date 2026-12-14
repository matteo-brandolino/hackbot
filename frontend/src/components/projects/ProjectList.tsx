import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query"
import { Link, useNavigate } from "@tanstack/react-router"
import { Trash2 } from "lucide-react"
import { useState } from "react"
import { type ProjectPublic, ProjectsService } from "@/client"
import { ScopeStatus } from "@/components/scope/ScopeStatus"
import { errorMessage, projectsQuery } from "@/lib/api"

function CreateProject({ first }: { first: boolean }) {
  const [name, setName] = useState("")
  const navigate = useNavigate()
  const queryClient = useQueryClient()
  const create = useMutation({
    mutationFn: async () =>
      (await ProjectsService.createProject({ body: { name } })).data,
    onSuccess: (project) => {
      queryClient.invalidateQueries({ queryKey: projectsQuery.queryKey })
      navigate({
        to: "/projects/$projectId",
        params: { projectId: project.id },
      })
    },
  })

  return (
    <form
      className="create"
      onSubmit={(event) => {
        event.preventDefault()
        if (name.trim() && !create.isPending) create.mutate()
      }}
    >
      <label htmlFor="project-name">
        {first ? "Name your first project" : "New project"}
      </label>
      <div className="create-row">
        <input
          id="project-name"
          className="field"
          value={name}
          maxLength={120}
          autoComplete="off"
          placeholder="e.g. acme-corp, or a PortSwigger lab"
          onChange={(event) => setName(event.target.value)}
        />
        <button
          type="submit"
          className="btn confirm large"
          disabled={!name.trim() || create.isPending}
        >
          {create.isPending ? "Creating…" : "Create project"}
        </button>
      </div>
      {create.isError && (
        <p className="problem" role="alert">
          {errorMessage(create.error)}
        </p>
      )}
    </form>
  )
}

function ProjectStop({ project }: { project: ProjectPublic }) {
  const [asking, setAsking] = useState(false)
  const queryClient = useQueryClient()
  const remove = useMutation({
    mutationFn: () =>
      ProjectsService.deleteProject({ path: { project_id: project.id } }),
    onSuccess: () => {
      queryClient.removeQueries({ queryKey: ["projects", project.id] })
      return queryClient.invalidateQueries({ queryKey: projectsQuery.queryKey })
    },
  })

  if (asking) {
    return (
      <li className="pstop asking">
        <p>
          Delete <strong>{project.name}</strong> and everything in it? This
          can't be undone.
          {remove.isError && (
            <span className="problem" role="alert">
              {" "}
              {errorMessage(remove.error)}
            </span>
          )}
        </p>
        <button
          type="button"
          className="btn danger"
          disabled={remove.isPending}
          onClick={() => remove.mutate()}
        >
          {remove.isPending ? "Deleting…" : "Delete project"}
        </button>
        <button
          type="button"
          className="btn ghost"
          // biome-ignore lint/a11y/noAutofocus: the row just replaced the focused button
          autoFocus
          onClick={() => setAsking(false)}
        >
          Keep it
        </button>
      </li>
    )
  }

  return (
    <li className="pstop">
      <Link to="/projects/$projectId" params={{ projectId: project.id }}>
        <span className="pstop-name">{project.name}</span>
        <span className="pstop-date">
          Created {new Date(project.created_at).toLocaleDateString()}
        </span>
        <ScopeStatus project={project} />
      </Link>
      <button
        type="button"
        className="iconbtn"
        aria-label={`Delete ${project.name}`}
        title="Delete project"
        onClick={() => setAsking(true)}
      >
        <Trash2 size={16} strokeWidth={2} />
      </button>
    </li>
  )
}

export function ProjectList() {
  const { data, isPending, error, refetch } = useQuery(projectsQuery)
  const empty = data?.count === 0

  return (
    <main className="page">
      <div className="page-in">
        <h1>{empty ? "No projects yet" : "Projects"}</h1>
        {empty && (
          <p className="lede">
            A project holds one target: its traffic, its map and your notes.
            Make one for each Intigriti program or practice lab. Scope is
            optional, and you can add it later.
          </p>
        )}
        {error ? (
          <div className="problem" role="alert">
            <p>{errorMessage(error)}</p>
            <button
              type="button"
              className="btn ghost"
              onClick={() => refetch()}
            >
              Try again
            </button>
          </div>
        ) : (
          <CreateProject first={empty} />
        )}
        {isPending && (
          <div className="skeleton" role="status" aria-label="Loading projects">
            <span />
            <span />
            <span />
          </div>
        )}
        {!!data?.count && (
          <ul className="pline">
            {data.data.map((project) => (
              <ProjectStop key={project.id} project={project} />
            ))}
          </ul>
        )}
      </div>
    </main>
  )
}
