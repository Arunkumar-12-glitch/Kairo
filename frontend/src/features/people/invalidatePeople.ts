import type { useQueryClient } from '@tanstack/react-query'

export function invalidatePeople(queryClient: ReturnType<typeof useQueryClient>) {
  void queryClient.invalidateQueries({ queryKey: ['people'] })
  void queryClient.invalidateQueries({ queryKey: ['org-units'] })
}
