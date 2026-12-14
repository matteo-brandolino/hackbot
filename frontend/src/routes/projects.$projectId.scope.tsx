import { createFileRoute } from "@tanstack/react-router"
import { ScopeEditor } from "@/components/scope/ScopeEditor"

export const Route = createFileRoute("/projects/$projectId/scope")({
  component: () => {
    const { projectId } = Route.useParams()
    return <ScopeEditor projectId={projectId} />
  },
})
