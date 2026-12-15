import { createFileRoute } from "@tanstack/react-router"
import { EndpointView } from "@/components/map/EndpointView"

export const Route = createFileRoute(
  "/projects/$projectId/_workspace/endpoints/$endpointId",
)({
  component: () => {
    const { projectId, endpointId } = Route.useParams()
    return (
      <EndpointView
        key={endpointId}
        projectId={projectId}
        endpointId={endpointId}
      />
    )
  },
})
