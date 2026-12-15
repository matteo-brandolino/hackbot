import { createRootRoute, Outlet } from "@tanstack/react-router"
import { Header } from "@/components/shell/Header"
import "@/components/shell/shell.css"
import "@/components/projects/projects.css"
import "@/components/scope/scope.css"
import "@/components/exchanges/exchanges.css"
import "@/components/filter/filter.css"
import "@/components/map/map.css"
import "@/components/map/suggestions.css"
import "@/components/notes/notes.css"
import "@/components/settings/settings.css"

export const Route = createRootRoute({
  component: () => (
    <div className="app">
      <Header />
      <Outlet />
    </div>
  ),
})
