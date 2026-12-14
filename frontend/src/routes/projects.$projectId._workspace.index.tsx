import { createFileRoute } from "@tanstack/react-router"
import { ProjectHome } from "@/components/projects/ProjectHome"

export const Route = createFileRoute("/projects/$projectId/_workspace/")({
  component: () => {
    const { projectId } = Route.useParams()
    return <ProjectHome projectId={projectId} />
  },
})
