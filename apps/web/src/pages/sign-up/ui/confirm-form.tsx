import {
  type Ref,
  type SubmitEvent,
  useEffect,
  useId,
  useRef,
  useState,
} from "react";

import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { FieldError } from "@shared/ui/field";

import { SIGN_UP_STRINGS } from "../config/strings";
import { CODE_LENGTH } from "../model/code-digits";
import { codeProblem, useCodeRequests } from "../model/code-requests";
import { failureTexts } from "../model/failure-texts";
import type { PendingSignUp } from "../model/pending-sign-up";
import { CodeInput } from "./code-input";

const STRINGS = SIGN_UP_STRINGS.confirm;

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
  const input = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [isIncomplete, setIsIncomplete] = useState(false);

  useEffect(() => {
    input.current?.focus();
  }, []);

  const { confirm, renew, isBusy, clearRequests } = useCodeRequests(id, {
    onRefusedCode: () => {
      input.current?.focus();
      input.current?.select();
    },
    onNewCode: () => {
      setCode("");
      input.current?.focus();
    },
  });

  /** Removes what the last request said. */
  const clearMessages = () => {
    clearRequests();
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
      confirm.mutate(code);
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
