import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useRef, useState } from "react";

import { ApiError, ApiErrorCode, apiRequest, type Schema } from "@shared/api";
import { useUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";
import { DialogClose, DialogFooter } from "@shared/ui/dialog";
import { Field } from "@shared/ui/field";

import { APP_STRINGS } from "../config/strings";
import { workspacesQuery } from "./open-workspace";

const STRINGS = APP_STRINGS.newSpace;

const hasCode = (error: Error | null, code: ApiErrorCode) =>
  error instanceof ApiError && error.code === code;

const isNameRefused = (error: Error | null) =>
  hasCode(error, ApiErrorCode.ValidationError);

export const NewWorkspaceForm = ({
  onCreated,
}: {
  onCreated: (workspace: Schema<"WorkspaceSummary">) => void;
}) => {
  const queryClient = useQueryClient();
  const name = useRef<HTMLInputElement>(null);
  const [isMissing, setIsMissing] = useState(false);
  const [isTyped, setIsTyped] = useState(false);
  useUnsavedInput(isTyped);

  const create = useMutation({
    mutationFn: (body: Schema<"WorkspaceName">) =>
      apiRequest("post", "/api/workspaces", { body }),
    onError: (error) => {
      if (isNameRefused(error)) {
        name.current?.focus();
      }
    },
    // Also after a failure: the workspace may have been saved although the answer was lost.
    // Not without a session: loading would cover the message that says so.
    onSettled: (_, error) => {
      if (!hasCode(error, ApiErrorCode.NotSignedIn)) {
        void queryClient.invalidateQueries({
          queryKey: workspacesQuery.queryKey,
        });
      }
    },
  });

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (create.isPending) {
      return;
    }
    const typedName = name.current?.value.trim() ?? "";
    setIsMissing(typedName === "");

    if (typedName === "") {
      create.reset();
      name.current?.focus();
    } else {
      // Not in `useMutation`: there it would also run after the person has closed the form.
      create.mutate(
        { name: typedName },
        {
          onSuccess: (workspace) => {
            // Without waiting for the list, which would delay opening the workspace.
            queryClient.setQueryData(
              workspacesQuery.queryKey,
              (workspaces = []) => [
                ...workspaces.filter(({ id }) => id !== workspace.id),
                workspace,
              ],
            );
            onCreated(workspace);
          },
        },
      );
    }
  };

  const nameError = () => {
    if (isMissing) {
      return STRINGS.nameMissing;
    }

    return isNameRefused(create.error) ? STRINGS.nameInvalid : undefined;
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-4"
    >
      {create.isError && !isNameRefused(create.error) && (
        <ChangeFailedAlert error={create.error} onReload={create.reset} />
      )}
      <Field
        ref={name}
        label={STRINGS.name}
        error={nameError()}
        type="text"
        name="workspace-name"
        autoComplete="off"
        placeholder={STRINGS.namePlaceholder}
        onChange={({ target }) => {
          setIsTyped(target.value.trim() !== "");
        }}
      />
      <DialogFooter>
        <DialogClose asChild>
          <Button variant="outline">
            {create.isPending ? STRINGS.close : STRINGS.cancel}
          </Button>
        </DialogClose>
        <Button
          type="submit"
          aria-disabled={create.isPending}
          className="aria-disabled:opacity-50"
        >
          {create.isPending ? STRINGS.submitting : STRINGS.submit}
        </Button>
      </DialogFooter>
    </form>
  );
};
