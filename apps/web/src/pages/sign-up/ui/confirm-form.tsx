import { useMutation, useQueryClient } from "@tanstack/react-query";
import {
  type Ref,
  type SubmitEvent,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

import { ApiError, ApiErrorCode, apiRequest, startSession } from "@shared/api";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { FieldError } from "@shared/ui/field";

import { SIGN_UP_STRINGS } from "../config/strings";
import { CODE_LENGTH } from "../model/code-digits";
import { failureTexts } from "../model/failure-texts";
import type { PendingSignUp } from "../model/pending-sign-up";
import { CodeInput } from "./code-input";

const STRINGS = SIGN_UP_STRINGS.confirm;

/** What is wrong with the code itself. Undefined if the request failed for another reason. */
const codeProblem = (error: Error | null) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.WrongCode:
      return STRINGS.codeWrong;
    case ApiErrorCode.CodeExpired:
      return STRINGS.codeExpired;
    default:
      return undefined;
  }
};

const CodeField = ({
  ref,
  value,
  problem,
  onChange,
}: {
  ref: Ref<HTMLInputElement>;
  value: string;
  problem: string | undefined;
  onChange: (value: string) => void;
}) => {
  const id = useId();
  const errorId = useId();

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium">
        {STRINGS.code}
      </label>
      <CodeInput
        ref={ref}
        id={id}
        value={value}
        onChange={onChange}
        errorId={problem === undefined ? undefined : errorId}
      />
      <div role="alert" className="empty:-mt-1.5">
        {problem !== undefined && (
          <FieldError id={errorId}>{problem}</FieldError>
        )}
      </div>
    </div>
  );
};

export const ConfirmForm = ({
  signUp: { id, email },
  onChangeEmail,
}: {
  signUp: PendingSignUp;
  onChangeEmail: () => void;
}) => {
  const queryClient = useQueryClient();
  const input = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [isIncomplete, setIsIncomplete] = useState(false);
  const params = { path: { sign_up_id: id } };

  useEffect(() => {
    input.current?.focus();
  }, []);

  const confirm = useMutation({
    mutationFn: () =>
      apiRequest("post", "/api/sign-ups/{sign_up_id}/confirmation", {
        params,
        body: { code },
      }),
    onSuccess: (account) => startSession(queryClient, account),
    onError: (error) => {
      if (codeProblem(error) !== undefined) {
        input.current?.focus();
        input.current?.select();
      }
    },
  });

  const renew = useMutation({
    mutationFn: () =>
      apiRequest("post", "/api/sign-ups/{sign_up_id}/code", { params }),
    onSuccess: () => {
      setCode("");
      input.current?.focus();
    },
  });
  const isBusy = confirm.isPending || renew.isPending;

  /** Removes what the last request said. */
  const clearMessages = () => {
    confirm.reset();
    renew.reset();
    setIsIncomplete(false);
  };

  const changeCode = (value: string) => {
    setCode(value);

    if (!isBusy) {
      clearMessages();
    }
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isBusy) {
      return;
    }
    clearMessages();

    if (code.length < CODE_LENGTH) {
      setIsIncomplete(true);
      input.current?.focus();
    } else {
      confirm.mutate();
    }
  };

  const sendNewCode = () => {
    if (!isBusy) {
      clearMessages();
      renew.mutate();
    }
  };

  const problem = isIncomplete
    ? STRINGS.codeIncomplete
    : codeProblem(confirm.error);
  const failure = renew.error ?? (problem === undefined ? confirm.error : null);

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {STRINGS.sentTo}{" "}
        <b className="font-semibold break-words text-foreground">{email}</b>.{" "}
        {STRINGS.explanation}
      </p>
      {failure !== null && <FailureAlert texts={failureTexts(failure)} />}
      <form
        method="post"
        noValidate
        onSubmit={submit}
        className="flex flex-col gap-3"
      >
        <CodeField
          ref={input}
          value={code}
          problem={problem}
          onChange={changeCode}
        />
        <Button
          type="submit"
          size="lg"
          aria-disabled={isBusy}
          className="aria-disabled:opacity-50"
        >
          {confirm.isPending ? STRINGS.submitting : STRINGS.submit}
        </Button>
        <Button
          type="button"
          variant="outline"
          size="lg"
          aria-disabled={isBusy}
          className="aria-disabled:opacity-50"
          onClick={sendNewCode}
        >
          {renew.isPending ? STRINGS.sendingNewCode : STRINGS.sendNewCode}
        </Button>
        <div
          role="status"
          className="text-[13px] text-success-foreground empty:-mt-3"
        >
          {renew.isSuccess && STRINGS.newCodeSent}
        </div>
      </form>
      <p className="m-0 text-[13px] text-(--color-zinc-600)">
        {STRINGS.noEmail}{" "}
        <button
          type="button"
          className="font-medium text-foreground underline"
          onClick={onChangeEmail}
        >
          {STRINGS.changeEmail}
        </button>
        .
      </p>
    </>
  );
};
