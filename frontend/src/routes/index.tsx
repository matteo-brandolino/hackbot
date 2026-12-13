import { createFileRoute } from "@tanstack/react-router"
import { Shell } from "@/components/shell/Shell"

export const Route = createFileRoute("/")({
  component: Shell,
})
