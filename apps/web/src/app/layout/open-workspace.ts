import { useQuery } from "@tanstack/react-query";
import { useMatch } from "react-router";

import { type Schema, workspacesQuery } from "@shared/api";
import { workspacePaths } from "@shared/config";

import { APP_STRINGS } from "../config/strings";

export const WORKSPACE_PATTERNS = workspacePaths(":workspaceId");

/**
 * The workspace of the address. Undefined if the address names none, if the person cannot open it,
 * and while the list is loading.
 */
export const useOpenWorkspace = () => {
  const match = useMatch(`${WORKSPACE_PATTERNS.home}/*`);
  const { data: workspaces } = useQuery(workspacesQuery);

  return workspaces?.find(({ id }) => id === match?.params.workspaceId);
};

/** Only a personal workspace has no name of its own. */
export const workspaceName = ({ name }: Schema<"WorkspaceSummary">) =>
  name ?? APP_STRINGS.personalSpace.name;
