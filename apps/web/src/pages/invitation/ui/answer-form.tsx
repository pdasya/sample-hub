import { useMutation, useQueryClient } from "@tanstack/react-query";
import type { ComponentProps } from "react";
import { useNavigate } from "react-router";

import { apiQuery, apiRequest, type Schema, sessionQuery } from "@shared/api";
import { workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";

import { INVITATION_STRINGS } from "../config/strings";
import { failureTexts } from "../model/failure-texts";

export const AnswerForm = ({
  id,
  account,
}: {
  id: string;
  account: Schema<"CurrentAccount">;
}) => {
  const queryClient = useQueryClient();
  const navigate = useNavigate();

  /**
   * Also after a refusal: the invitation may have ended, or somebody else may be signed in by now,
   * and then the page explains that instead of this form.
   */
  const checkAgain = () =>
    Promise.all([
      queryClient.invalidateQueries({ queryKey: sessionQuery.queryKey }),
      queryClient.invalidateQueries({
        queryKey: apiQuery("/api/invitations/{invitation_id}", {
          params: { path: { invitation_id: id } },
        }).queryKey,
      }),
    ]);

  const answer = useMutation({
    mutationFn: (value: Schema<"Answer">) =>
      apiRequest("post", "/api/invitations/{invitation_id}/answer", {
        params: { path: { invitation_id: id } },
        body: { answer: value },
      }),
    onSuccess: async ({ workspace_id: workspaceId }) => {
      if (workspaceId === null) {
        await checkAgain();

        return;
      }
      // An old list without the new space would say that it cannot be opened.
      queryClient.removeQueries({
        queryKey: apiQuery("/api/workspaces").queryKey,
      });
      await navigate(workspacePaths(workspaceId).home, { replace: true });
    },
    onError: checkAgain,
  });

  const renderButton = (
    value: Schema<"Answer">,
    variant: ComponentProps<typeof Button>["variant"],
  ) => {
    const { action, sending } = INVITATION_STRINGS.answers[value];

    return (
      <Button
        size="lg"
        variant={variant}
        aria-disabled={answer.isPending}
        className="aria-disabled:opacity-50"
        onClick={() => {
          if (!answer.isPending) {
            answer.mutate(value);
          }
        }}
      >
        {answer.isPending && answer.variables === value ? sending : action}
      </Button>
    );
  };

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {INVITATION_STRINGS.signedInAs}{" "}
        <b className="font-semibold break-words text-foreground">
          {account.name}
        </b>
        .
      </p>
      {answer.isError && <FailureAlert texts={failureTexts(answer.error)} />}
      <div className="flex flex-col gap-3">
        {renderButton("accept", "default")}
        {renderButton("decline", "outline")}
      </div>
    </>
  );
};
