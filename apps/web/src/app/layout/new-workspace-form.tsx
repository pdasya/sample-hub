import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useRef, useState } from "react";

import { ApiError, ApiErrorCode, apiRequest, type Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";
import { DialogClose, DialogFooter } from "@shared/ui/dialog";
import { Field } from "@shared/ui/field";

import { APP_STRINGS } from "../config/strings";
import { workspacesQuery } from "./open-workspace";

const STRINGS = APP_STRINGS.newSpace;

const isNameRefused = (error: Error | null) =>
  error instanceof ApiError && error.code === ApiErrorCode.ValidationError;

export const NewWorkspaceForm = ({
  onCreated,
}: {
  onCreated: (workspace: Schema<"WorkspaceSummary">) => void;
}) => {
  const queryClient = useQueryClient();
  const name = useRef<HTMLInputElement>(null);
  const [isMissing, setIsMissing] = useState(false);

  const create = useMutation({
    mutationFn: (body: Schema<"WorkspaceName">) =>
      apiRequest("post", "/api/workspaces", { body }),
    onSuccess: async (workspace) => {
      // A list that was asked for before would arrive without the new workspace.
      await queryClient.cancelQueries({ queryKey: workspacesQuery.queryKey });
      queryClient.setQueryData(workspacesQuery.queryKey, (workspaces = []) => [
        ...workspaces,
        workspace,
      ]);
    },
    onError: (error) => {
      if (isNameRefused(error)) {
        name.current?.focus();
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
      create.mutate({ name: typedName }, { onSuccess: onCreated });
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
      />
      <DialogFooter>
        <DialogClose asChild>
          <Button variant="outline">{STRINGS.cancel}</Button>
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
