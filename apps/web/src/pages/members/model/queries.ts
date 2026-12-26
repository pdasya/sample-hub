import { useQuery, useQueryClient } from "@tanstack/react-query";

import { apiQuery } from "@shared/api";

const workspacesQuery = apiQuery("/api/workspaces");

export const membersQuery = (workspaceId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/members", {
    params: { path: { workspace_id: workspaceId } },
  });

export const invitationsQuery = (workspaceId: string) =>
  apiQuery("/api/workspaces/{workspace_id}/invitations", {
    params: { path: { workspace_id: workspaceId } },
  });

/** From the list that the navigation has already loaded. */
export const useWorkspace = (workspaceId: string) =>
  useQuery(workspacesQuery).data?.find(({ id }) => id === workspaceId);

/**
 * Loads everything on this screen again. A change of a member also ends their invitations, and one's
 * own role decides which buttons there are.
 */
export const useRefresh = (workspaceId: string) => {
  const queryClient = useQueryClient();

  return () =>
    Promise.all(
      [
        workspacesQuery.queryKey,
        membersQuery(workspaceId).queryKey,
        invitationsQuery(workspaceId).queryKey,
      ].map((queryKey) => queryClient.invalidateQueries({ queryKey })),
    );
};
