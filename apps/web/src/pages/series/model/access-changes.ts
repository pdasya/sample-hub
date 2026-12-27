import { useMutation, useQueryClient } from "@tanstack/react-query";

import { ApiErrorCode, apiRequest, hasCode, type Schema } from "@shared/api";

import { matrixQuery, seriesListQuery, seriesMembersQuery } from "./queries";

export type GivenRole = Schema<"SeriesRoleChange">["role"];

export type AccessChange =
  /** `version` is the one of the series that the person saw. */
  | { groupAccess: Schema<"GroupAccess">; version: number }
  /** Null takes away the role in the series, and leaves the one through the space. */
  | { member: Schema<"SeriesMemberSummary">; role: GivenRole | null };

const isGiven = (role: Schema<"Role"> | null): role is GivenRole | null =>
  role !== "owner";

const changeRole = (
  path: { workspace_id: string; series_id: string; account_id: string },
  previousRole: Schema<"Role"> | null,
  role: GivenRole | null,
) => {
  const route =
    "/api/workspaces/{workspace_id}/series/{series_id}/members/{account_id}";

  return role === null
    ? apiRequest("delete", route, { params: { path } })
    : apiRequest("put", route, {
        params: { path },
        body: {
          role,
          previous_role: isGiven(previousRole) ? previousRole : null,
        },
      });
};

export const useRefreshAccess = (workspaceId: string, seriesId: string) => {
  const queryClient = useQueryClient();

  return () =>
    Promise.all(
      [
        // Holds the version of the series, and whether one may still decide on the access.
        matrixQuery(workspaceId, seriesId).queryKey,
        seriesMembersQuery(workspaceId, seriesId).queryKey,
        seriesListQuery(workspaceId).queryKey,
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );
};

/** After a success the change stays pending until the dialog shows it. */
export const useAccessChange = (workspaceId: string, seriesId: string) => {
  const queryClient = useQueryClient();
  const refresh = useRefreshAccess(workspaceId, seriesId);

  return useMutation({
    mutationFn: async (change: AccessChange) => {
      const path = { workspace_id: workspaceId, series_id: seriesId };

      if ("member" in change) {
        const { account_id: accountId, direct_role: previousRole } =
          change.member;
        await changeRole(
          { ...path, account_id: accountId },
          previousRole,
          change.role,
        );
      } else {
        const series = await apiRequest(
          "patch",
          "/api/workspaces/{workspace_id}/series/{series_id}/access",
          {
            params: { path },
            body: {
              group_access: change.groupAccess,
              version: change.version,
            },
          },
        );
        // Also if loading the matrix again fails, a closed series must not look open.
        queryClient.setQueryData(
          matrixQuery(workspaceId, seriesId).queryKey,
          (matrix) => matrix && { ...matrix, series },
        );
      }
    },
    onSettled: (_, error) => {
      if (error === null) {
        return refresh();
      }

      // After a conflict the person loads the current version with the button of the message.
      // Without a session, loading would cover the message or lead to the sign-in screen.
      if (
        !hasCode(error, ApiErrorCode.EditConflict) &&
        !hasCode(error, ApiErrorCode.NotSignedIn)
      ) {
        void refresh();
      }

      return undefined;
    },
  });
};
