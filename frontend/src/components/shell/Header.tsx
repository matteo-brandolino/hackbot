import { useQuery } from "@tanstack/react-query"
import { Link, useParams } from "@tanstack/react-router"
import { Check, ChevronDown, Plus, Settings } from "lucide-react"
import { useRef } from "react"
import { ScopeStatus } from "@/components/scope/ScopeStatus"
import { projectQuery, projectsQuery } from "@/lib/api"
import { BurpSync } from "./BurpSync"

function BrandMark() {
  return (
    <svg width="20" height="20" viewBox="0 0 20 20" aria-hidden="true">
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

function ProjectSwitcher({ projectId }: { projectId: string }) {
  const { data: projects } = useQuery(projectsQuery)
  const { data: current } = useQuery(projectQuery(projectId))
  const button = useRef<HTMLButtonElement>(null)
  const menu = useRef<HTMLDivElement>(null)

  // The popover lives in the top layer, so it has to be told where its button is.
  const place = () => {
    const box = button.current?.getBoundingClientRect()
    if (!box || !menu.current) return
    menu.current.style.left = `${box.left}px`
    menu.current.style.top = `${box.bottom + 8}px`
  }
  const close = () => menu.current?.hidePopover()

  return (
    <>
      <button
        ref={button}
        type="button"
        className="proj"
        popoverTarget="project-switcher"
        onClick={place}
      >
        <span className="projname">{current?.name ?? "Project"}</span>
        <ChevronDown className="chev" size={15} strokeWidth={2.25} />
      </button>
      <div
        ref={menu}
        id="project-switcher"
        popover="auto"
        className="switcher"
        aria-label="Switch project"
        role="dialog"
      >
        <ul>
          {projects?.data.map((project) => (
            <li key={project.id}>
              <Link
                to="/projects/$projectId"
                params={{ projectId: project.id }}
                onClick={close}
                aria-current={project.id === projectId ? "true" : undefined}
              >
                <span className="projname">{project.name}</span>
                {project.id === projectId && (
                  <Check size={15} strokeWidth={2.5} aria-hidden="true" />
                )}
              </Link>
            </li>
          ))}
        </ul>
        <Link to="/" className="switcher-all" onClick={close}>
          <Plus size={15} strokeWidth={2.5} aria-hidden="true" />
          New project, or manage all
        </Link>
      </div>
    </>
  )
}

function ScopeChip({ projectId }: { projectId: string }) {
  const { data: project } = useQuery(projectQuery(projectId))
  if (!project) return null
  return (
    <Link
      to="/projects/$projectId/scope"
      params={{ projectId }}
      className="scopechip"
      title="Open the scope editor"
    >
      <ScopeStatus project={project} />
    </Link>
  )
}

export function Header() {
  const { projectId } = useParams({ strict: false })
  const settings = (
    <Link
      to="/settings"
      className="iconbtn gear"
      aria-label="Settings"
      title="Settings"
    >
      <Settings size={17} strokeWidth={2} />
    </Link>
  )
  const bar = (
    <>
      <Link to="/" className="brand" aria-label="Interchange, all projects">
        <BrandMark />
        <span className="wordmark">
          Inter<b>change</b>
        </span>
      </Link>
      {projectId && <ProjectSwitcher projectId={projectId} />}
      {projectId && <ScopeChip projectId={projectId} />}
    </>
  )
  if (!projectId)
    return (
      <header className="hdr">
        {bar}
        {settings}
      </header>
    )
  return (
    <BurpSync key={projectId} projectId={projectId} end={settings}>
      {bar}
    </BurpSync>
  )
}
