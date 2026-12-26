import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { CODE_LENGTH } from "@shared/lib/code-digits";
import { codeProblem } from "@shared/lib/code-problem";
import { Button } from "@shared/ui/button";
import { CodeField } from "@shared/ui/code-field";
import { FailureAlert } from "@shared/ui/failure-alert";
import { NewCodeButton, NoEmailHelp } from "@shared/ui/new-code";

import { SIGN_UP_STRINGS } from "../config/strings";
import { useCodeRequests } from "../model/code-requests";
import { failureTexts } from "../model/failure-texts";
import type { PendingSignUp } from "../model/pending-sign-up";

const STRINGS = SIGN_UP_STRINGS.confirm;
const GONE = SIGN_UP_STRINGS.failed.signUpGone;

const isGone = (error: Error | null) =>
  error instanceof ApiError && error.code === ApiErrorCode.NotFound;

/** Instead of the form: neither a code nor a new one can help any more. */
const ClosedSignUp = ({ onFillInAgain }: { onFillInAgain: () => void }) => {
  const button = useRef<HTMLButtonElement>(null);

  // The button that had the focus is gone.
  useEffect(() => {
    button.current?.focus();
  }, []);

  return (
    <>
      <FailureAlert texts={GONE} />
      <Button ref={button} type="button" size="lg" onClick={onFillInAgain}>
        {GONE.fillInAgain}
      </Button>
    </>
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

  if (isGone(renew.error)) {
    return <ClosedSignUp onFillInAgain={onChangeEmail} />;
  }

  const problem = isIncomplete
    ? SHARED_STRINGS.emailCode.incomplete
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
        <NewCodeButton
          isBusy={isBusy}
          isSending={renew.isPending}
          sentText={renew.isSuccess ? STRINGS.newCodeSent : undefined}
          onSend={sendNewCode}
        />
      </form>
      <NoEmailHelp onChangeEmail={onChangeEmail} />
    </>
  );
};
