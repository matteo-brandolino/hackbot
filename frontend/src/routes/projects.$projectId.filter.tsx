import { createFileRoute } from "@tanstack/react-router"
import { FilterEditor } from "@/components/filter/FilterEditor"

export const Route = createFileRoute("/projects/$projectId/filter")({
  component: () => {
    const { projectId } = Route.useParams()
    return <FilterEditor key={projectId} projectId={projectId} />
  },
})
