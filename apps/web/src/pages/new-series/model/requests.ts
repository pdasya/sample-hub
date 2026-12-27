import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiQuery, apiRequest, type Schema } from "@shared/api";

export const quantitiesQuery = apiQuery("/api/quantities");

const pathOf = (workspaceId: string) => ({
  params: { path: { workspace_id: workspaceId } },
});

export const stepTemplatesQuery = (workspaceId: string) =>
  apiQuery(
    "/api/workspaces/{workspace_id}/step-templates",
    pathOf(workspaceId),
  );

export const stepTypesQuery = (workspaceId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/step-types", pathOf(workspaceId));

const seriesQuery = (workspaceId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/series", pathOf(workspaceId));

export const useCreateSeries = (workspaceId: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (body: Schema<"NewSeries">) =>
      apiRequest("post", "/api/workspaces/{workspace_id}/series", {
        ...pathOf(workspaceId),
        body,
      }),
    // So that a list that was loaded before does not open without the new series.
    onSuccess: (series) => {
      queryClient.setQueryData(
        seriesQuery(workspaceId).queryKey,
        (list) => list && [series, ...list],
      );
    },
  });
};
