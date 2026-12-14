import { createFileRoute } from "@tanstack/react-router"
import { Workspace } from "@/components/projects/Workspace"

export const Route = createFileRoute("/projects/$projectId/_workspace")({
  component: () => {
    const { projectId } = Route.useParams()
    return <Workspace key={projectId} projectId={projectId} />
  },
})
