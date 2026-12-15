import { infiniteQueryOptions, queryOptions } from "@tanstack/react-query"
import { isAxiosError } from "axios"
import {
  BurpService,
  ExchangesService,
  FilterService,
  ProjectsService,
  ScopeService,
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

/** Cheap for Burp: it never opens an approval dialog there. */
export const burpQuery = queryOptions({
  queryKey: ["burp"],
  queryFn: async () => (await BurpService.readStatus()).data,
  refetchInterval: 15_000,
})

const PAGE = 200

/** `hidden`: what the filter or the scope excludes, in place of the rest. */
export const exchangesQuery = (projectId: string, hidden = false) =>
  infiniteQueryOptions({
    queryKey: ["projects", projectId, "exchanges", { hidden }],
    initialPageParam: 0,
    queryFn: async ({ pageParam }) =>
      (
        await ExchangesService.readExchanges({
          path: { project_id: projectId },
          query: { offset: pageParam, limit: PAGE, hidden },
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
    if (Array.isArray(detail) && detail[0]?.msg) return detail[0].msg
    if (!error.response) return "The backend is not responding. Is it running?"
    return `The backend answered with HTTP ${error.response.status}.`
  }
  return "Something went wrong. Try again."
}
