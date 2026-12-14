import { createFileRoute } from "@tanstack/react-router"
import { Inspector } from "@/components/exchanges/Inspector"

export const Route = createFileRoute(
  "/projects/$projectId/_workspace/exchanges/$exchangeId",
)({
  component: () => {
    const { projectId, exchangeId } = Route.useParams()
    return (
      <Inspector
        key={exchangeId}
        projectId={projectId}
        exchangeId={exchangeId}
      />
    )
  },
})
