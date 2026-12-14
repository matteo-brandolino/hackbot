import { createFileRoute } from "@tanstack/react-router"
import { ProjectHome } from "@/components/projects/ProjectHome"

export const Route = createFileRoute("/projects/$projectId/")({
  component: () => {
    const { projectId } = Route.useParams()
    return <ProjectHome key={projectId} projectId={projectId} />
  },
})
