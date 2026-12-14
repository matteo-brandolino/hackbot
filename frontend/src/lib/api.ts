import { queryOptions } from "@tanstack/react-query"
import { isAxiosError } from "axios"
import { ProjectsService, ScopeService } from "@/client"

export const projectsQuery = queryOptions({
  queryKey: ["projects"],
  queryFn: async () => (await ProjectsService.readProjects()).data,
})

export const projectQuery = (projectId: string) =>
  queryOptions({
    queryKey: ["projects", projectId],
    queryFn: async () =>
      (await ProjectsService.readProject({ path: { project_id: projectId } }))
        .data,
  })

export const scopeQuery = (projectId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "scope"],
    queryFn: async () =>
      (await ScopeService.readScope({ path: { project_id: projectId } })).data,
  })

/** What went wrong, in words the hunter can act on. */
export function errorMessage(error: unknown): string {
  if (isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
    if (!error.response) return "The backend is not responding. Is it running?"
    return `The backend answered with HTTP ${error.response.status}.`
  }
  return "Something went wrong. Try again."
}
