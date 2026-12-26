import { useMutation } from "@tanstack/react-query";
import { matchPath, useNavigate } from "react-router";

import { ApiError, ApiErrorCode, apiRequest, type Schema } from "@shared/api";
import { PATHS, workspacePaths } from "@shared/config";

import { useRefresh } from "./queries";

export const hasCode = (error: Error | null, code: ApiErrorCode) =>
  error instanceof ApiError && error.code === code;

/** After a success the change stays pending until the lists show it. */
const useRefreshAfterChange = (workspaceId: string) => {
  const refresh = useRefresh(workspaceId);

  return (_: unknown, error: Error | null) => {
    if (error === null) {
      return refresh();
    }

    // After a conflict the person loads the current version with the button of the message. Without
    // a session, loading would lead to the sign-in screen and lose what was typed.
    if (
      !hasCode(error, ApiErrorCode.EditConflict) &&
      !hasCode(error, ApiErrorCode.NotSignedIn)
    ) {
      void refresh();
    }

    return undefined;
  };
};

export interface MemberChange {
  member: Schema<"WorkspaceMemberSummary">;
  isSelf: boolean;
  /** Null removes the member. */
  role: Schema<"Role"> | null;
}

export const useMemberChange = (workspaceId: string) => {
  const navigate = useNavigate();
  const onSettled = useRefreshAfterChange(workspaceId);

  return useMutation({
    mutationFn: ({ member, role }: MemberChange) => {
      const params = {
        path: { workspace_id: workspaceId, account_id: member.account_id },
      };

      return role === null
        ? apiRequest(
            "delete",
            "/api/workspaces/{workspace_id}/members/{account_id}",
            { params },
          )
        : apiRequest(
            "patch",
            "/api/workspaces/{workspace_id}/members/{account_id}",
            { params, body: { role, version: member.version } },
          );
    },
    onSuccess: async (_, { isSelf, role }) => {
      // Before the lists are loaded again, which would say that the space cannot be opened. Not if
      // the person has gone to another screen in the meantime.
      if (
        isSelf &&
        role === null &&
        matchPath(
          workspacePaths(workspaceId).members,
          window.location.pathname,
        ) !== null
      ) {
        await navigate(PATHS.home);
      }
    },
    onSettled,
  });
};

/** Also sends an invitation again: the API replaces an open one for the same address. */
export const useInvite = (workspaceId: string) =>
  useMutation({
    mutationFn: (body: Schema<"NewInvitation">) =>
      apiRequest("post", "/api/workspaces/{workspace_id}/invitations", {
        params: { path: { workspace_id: workspaceId } },
        body,
      }),
    onSettled: useRefreshAfterChange(workspaceId),
  });

export const useWithdrawal = (
  workspaceId: string,
  // Not for `mutate`: its row is gone before that would run.
  onSuccess: () => void,
) =>
  useMutation({
    mutationFn: (invitationId: string) =>
      apiRequest(
        "delete",
        "/api/workspaces/{workspace_id}/invitations/{invitation_id}",
        {
          params: {
            path: { workspace_id: workspaceId, invitation_id: invitationId },
          },
        },
      ),
    onSuccess,
    onSettled: useRefreshAfterChange(workspaceId),
  });
