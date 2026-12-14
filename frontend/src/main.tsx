import "@fontsource/hanken-grotesk/400.css"
import "@fontsource/hanken-grotesk/500.css"
import "@fontsource/hanken-grotesk/600.css"
import "@fontsource/hanken-grotesk/700.css"
import "@fontsource/hanken-grotesk/800.css"
import "@fontsource/jetbrains-mono/400.css"
import "@fontsource/jetbrains-mono/500.css"

import { QueryClient, QueryClientProvider } from "@tanstack/react-query"
import { createRouter, RouterProvider } from "@tanstack/react-router"
import { StrictMode } from "react"
import ReactDOM from "react-dom/client"
import "./index.css"
import { client } from "./client/client.gen"
import { routeTree } from "./routeTree.gen"

// The backend serves this page, so the API is on the same origin.
client.setConfig({ baseURL: "" })

// Single-user, local, no-auth tool: no token injection, no 401/403 redirect.
const queryClient = new QueryClient({
  defaultOptions: { queries: { retry: 1 } },
})

const router = createRouter({ routeTree })
declare module "@tanstack/react-router" {
  interface Register {
    router: typeof router
  }
}

const rootElement = document.getElementById("root")
if (!rootElement) {
  throw new Error("Root element #root not found in index.html")
}

ReactDOM.createRoot(rootElement).render(
  <StrictMode>
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>
  </StrictMode>,
)
