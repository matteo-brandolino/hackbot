import { useQueryClient } from "@tanstack/react-query"

/** Refreshes the notes, and the map and the lists, which count them. */
export function useNotesChanged(projectId: string) {
  const queryClient = useQueryClient()
  return () =>
    Promise.all(
      ["map", "exchanges"].map((key) =>
        queryClient.invalidateQueries({
          queryKey: ["projects", projectId, key],
        }),
      ),
    )
}
