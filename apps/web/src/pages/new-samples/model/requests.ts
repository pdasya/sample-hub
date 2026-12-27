import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiQuery, apiRequest, type Schema } from "@shared/api";

const pathOf = (workspaceId: string, seriesId: string) => ({
  params: { path: { workspace_id: workspaceId, series_id: seriesId } },
});

export const seriesQuery = (workspaceId: string, seriesId: string) =>
  apiQuery(
    "/api/workspaces/{workspace_id}/series/{series_id}",
    pathOf(workspaceId, seriesId),
  );

const matrixQuery = (workspaceId: string, seriesId: string) =>
  apiQuery(
    "/api/workspaces/{workspace_id}/series/{series_id}/matrix",
    pathOf(workspaceId, seriesId),
  );

export const useCreateSamples = (workspaceId: string, seriesId: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (body: Schema<"NewSamples">) =>
      apiRequest(
        "post",
        "/api/workspaces/{workspace_id}/series/{series_id}/samples",
        { ...pathOf(workspaceId, seriesId), body },
      ),
    // Otherwise the page of the series would first open without the new samples. It is loaded again
    // if the person has already gone back there.
    onSuccess: () => {
      void queryClient.resetQueries({
        queryKey: matrixQuery(workspaceId, seriesId).queryKey,
      });
    },
  });
};
