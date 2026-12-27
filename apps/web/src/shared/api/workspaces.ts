import { useQuery } from "@tanstack/react-query";

import { apiQuery } from "./client";

/** Only the workspaces that the person can open. */
export const workspacesQuery = apiQuery("/api/workspaces");

/** From the list that the navigation has already loaded. */
export const useWorkspace = (workspaceId: string) =>
  useQuery(workspacesQuery).data?.find(({ id }) => id === workspaceId);
