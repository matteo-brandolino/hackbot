import { createFileRoute } from "@tanstack/react-router"
import { AreaView } from "@/components/map/AreaView"

export const Route = createFileRoute(
  "/projects/$projectId/_workspace/areas/$areaId",
)({
  component: () => <AreaView {...Route.useParams()} />,
})
