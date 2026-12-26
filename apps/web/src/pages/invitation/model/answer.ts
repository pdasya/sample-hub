import { useMutation, useQueryClient } from "@tanstack/react-query";
import { useEffect, useEffectEvent } from "react";
import { useNavigate } from "react-router";

import { apiQuery, apiRequest, type Schema, sessionQuery } from "@shared/api";
import { workspacePaths } from "@shared/config";

type Answer = Schema<"Answer">;

export const invitationQuery = (id: string) =>
  apiQuery("/api/invitations/{invitation_id}", {
    params: { path: { invitation_id: id } },
  });

/**
 * For the page and not for the form, because the form can disappear before the answer arrives: a
 * check in the background already finds an accepted invitation.
 */
export const useAnswer = (id: string, accountId: string | undefined) => {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { queryKey } = invitationQuery(id);

  const request = useMutation({
    mutationFn: (answer: Answer) =>
      apiRequest("post", "/api/invitations/{invitation_id}/answer", {
        params: { path: { invitation_id: id } },
        body: { answer },
      }),
    onSuccess: ({ workspace_id: workspaceId }) => {
      if (workspaceId === null) {
        queryClient.setQueryData(queryKey, {
          state: "declined",
          details: null,
        });
      } else {
        // An old list without the new space would say that it cannot be opened.
        queryClient.removeQueries({
          queryKey: apiQuery("/api/workspaces").queryKey,
        });
      }
    },
    // The invitation may have ended, or somebody else may be signed in by now. Then the page
    // explains that instead of the failure.
    onError: () =>
      Promise.all([
        queryClient.invalidateQueries({ queryKey: sessionQuery.queryKey }),
        queryClient.invalidateQueries({ queryKey }),
      ]),
  });

  const forgetFailure = useEffectEvent(() => {
    if (request.isError) {
      request.reset();
    }
  });

  // The failure of one account says nothing to the next one, or after signing in again.
  useEffect(() => {
    forgetFailure();
  }, [accountId]);

  const send = (answer: Answer) => {
    if (request.isPending) {
      return;
    }
    request.mutate(answer, {
      // Not in `useMutation`: there it would also run after the person has left this page.
      onSuccess: ({ workspace_id: workspaceId }) => {
        if (workspaceId !== null) {
          void navigate(workspacePaths(workspaceId).home, { replace: true });
        }
      },
    });
  };

  return {
    send,
    sending: request.isPending ? request.variables : undefined,
    error: request.error,
  };
};
