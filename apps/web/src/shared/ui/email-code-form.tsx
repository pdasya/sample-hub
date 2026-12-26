import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { SHARED_STRINGS } from "../config";
import { CODE_LENGTH } from "../lib/code-digits";
import { codeProblem } from "../lib/code-problem";
import { Button } from "./button";
import { ClosedForm } from "./closed-form";
import { CodeField } from "./code-field";
import { FailureAlert } from "./failure-alert";
import { NewCodeButton, NoEmailHelp } from "./new-code";

const STRINGS = SHARED_STRINGS.emailCode;

/** Asks for the code that was sent to a new address. */
export const EmailCodeForm = <Step,>({
  email,
  explanation,
  onConfirm,
  onConfirmed,
  onRenew,
  failureTexts,
  closed,
  onChangeEmail,
}: {
  email: string;
  /** Follows the sentence with the address. */
  explanation: string;
  onConfirm: (code: string) => Promise<Step>;
  /** Leads on. Not called if the person has left the page before the answer came. */
  onConfirmed?: (step: Step) => void;
  onRenew: () => Promise<unknown>;
  failureTexts: (error: Error) => { title: string; explanation: string };
  /** What to show instead of the form once no code can help. */
  closed: {
    isClosed: (error: Error) => boolean;
    texts: { title: string; explanation: string; action: string };
    /** Otherwise `onChangeEmail`. */
    onAction?: () => void;
  };
  onChangeEmail: () => void;
}) => {
  const input = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [isIncomplete, setIsIncomplete] = useState(false);

  useEffect(() => {
    input.current?.focus();
  }, []);

  const confirm = useMutation({
    mutationFn: onConfirm,
    onError: (error) => {
      if (codeProblem(error) !== undefined) {
        input.current?.focus();
        input.current?.select();
      }
    },
  });
  const renew = useMutation({
    mutationFn: onRenew,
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
      confirm.mutate(code, {
        onSuccess: (step) => {
          onConfirmed?.(step);
        },
      });
    }
  };

  const sendNewCode = () => {
    if (!isBusy) {
      clearMessages();
      renew.mutate();
    }
  };

  const error = renew.error ?? confirm.error;

  if (error !== null && closed.isClosed(error)) {
    return (
      <ClosedForm
        texts={closed.texts}
        onAction={closed.onAction ?? onChangeEmail}
      />
    );
  }

  const problem = isIncomplete
    ? STRINGS.incomplete
    : codeProblem(confirm.error);
  const failure = renew.error ?? (problem === undefined ? confirm.error : null);

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {STRINGS.sentTo}{" "}
        <b className="font-semibold break-words text-foreground">{email}</b>.{" "}
        {explanation}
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
