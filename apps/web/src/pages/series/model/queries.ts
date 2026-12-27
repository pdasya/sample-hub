import { apiQuery } from "@shared/api";

export const matrixQuery = (workspaceId: string, seriesId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/series/{series_id}/matrix", {
    params: { path: { workspace_id: workspaceId, series_id: seriesId } },
  });

/** Everyone in the space, also those who cannot open the series. */
export const seriesMembersQuery = (workspaceId: string, seriesId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/series/{series_id}/members", {
    params: { path: { workspace_id: workspaceId, series_id: seriesId } },
  });

export const seriesListQuery = (workspaceId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/series", {
    params: { path: { workspace_id: workspaceId } },
  });
