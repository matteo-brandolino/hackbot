import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query"
import { isAxiosError } from "axios"
import {
  BurpService,
  ExchangesService,
  FilterService,
  LlmService,
  MapService,
  type NoteLevel,
  NotesService,
  ProjectsService,
  ScopeService,
  SuggestionsService,
} from "@/client"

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

export const filterQuery = (projectId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "filter"],
    queryFn: async () =>
      (await FilterService.readFilter({ path: { project_id: projectId } }))
        .data,
  })

export const mapQuery = (projectId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "map"],
    queryFn: async () =>
      (await MapService.readMap({ path: { project_id: projectId } })).data,
  })

export const endpointQuery = (projectId: string, endpointId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "map", endpointId],
    queryFn: async () =>
      (
        await MapService.readEndpoint({
          path: { project_id: projectId, endpoint_id: endpointId },
        })
      ).data,
  })

/** Areas proposed by the AI, waiting for a decision. */
export const suggestionsQuery = (projectId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "map", "suggestions"],
    queryFn: async () =>
      (
        await SuggestionsService.readSuggestions({
          path: { project_id: projectId },
        })
      ).data,
  })

/** Under "map", because a change of the map can move notes. */
export const notesQuery = (
  projectId: string,
  level: NoteLevel,
  targetId: string,
) =>
  queryOptions({
    queryKey: ["projects", projectId, "map", "notes", level, targetId],
    queryFn: async () =>
      (
        await NotesService.readNotes({
          path: { project_id: projectId },
          query: { level, target_id: targetId },
        })
      ).data,
  })

export const llmSettingsQuery = queryOptions({
  queryKey: ["llm", "settings"],
  queryFn: async () => (await LlmService.readSettings()).data,
})

export const llmStatusQuery = queryOptions({
  queryKey: ["llm", "status"],
  queryFn: async () => (await LlmService.readStatus()).data,
})

/** Cheap for Burp: it never opens an approval dialog there. */
export const burpQuery = queryOptions({
  queryKey: ["burp"],
  queryFn: async () => (await BurpService.readStatus()).data,
  refetchInterval: 15_000,
})

const PAGE = 200

/**
 * `hidden`: what the filter or the scope excludes, in place of the rest.
 * `endpoint_id`: those of one endpoint of the map.
 */
export const exchangesQuery = (
  projectId: string,
  which: { hidden?: boolean; endpoint_id?: string } = {},
) =>
  infiniteQueryOptions({
    queryKey: ["projects", projectId, "exchanges", which],
    initialPageParam: 0,
    queryFn: async ({ pageParam }) =>
      (
        await ExchangesService.readExchanges({
          path: { project_id: projectId },
          query: { offset: pageParam, limit: PAGE, ...which },
        })
      ).data,
    getNextPageParam: (last, pages) => {
      const loaded = pages.length * PAGE
      return loaded < last.count ? loaded : undefined
    },
  })

export const exchangeQuery = (projectId: string, exchangeId: string) =>
  queryOptions({
    queryKey: ["projects", projectId, "exchange", exchangeId],
    queryFn: async () =>
      (
        await ExchangesService.readExchange({
          path: { project_id: projectId, exchange_id: exchangeId },
        })
      ).data,
    // Captured traffic changes only with a sync, which invalidates this.
    staleTime: Number.POSITIVE_INFINITY,
  })

/** What went wrong, in words the hunter can act on. */
export function errorMessage(error: unknown): string {
  if (isAxiosError(error)) {
    const detail = error.response?.data?.detail
    if (typeof detail === "string") return detail
    if (Array.isArray(detail) && detail[0]?.msg)
      return detail[0].msg.replace(/^Value error, /, "")
    if (!error.response) return "The backend is not responding. Is it running?"
    return `The backend answered with HTTP ${error.response.status}.`
  }
  return "Something went wrong. Try again."
}
