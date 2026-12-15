import { createFileRoute } from "@tanstack/react-router"
import { Suggestions } from "@/components/map/Suggestions"

export const Route = createFileRoute(
  "/projects/$projectId/_workspace/suggestions",
)({
  component: () => {
    const { projectId } = Route.useParams()
    return <Suggestions key={projectId} projectId={projectId} />
  },
})
