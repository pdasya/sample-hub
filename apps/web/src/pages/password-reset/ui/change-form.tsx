import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { CODE_LENGTH } from "@shared/lib/code-digits";
import { codeProblem } from "@shared/lib/code-problem";
import {
  type ConfirmationProblem,
  findConfirmationProblem,
  findConfirmationProblemWhileTyping,
  findPasswordProblem,
  passwordLength,
  type PasswordProblem,
  readPasswordProblem,
} from "@shared/lib/new-password";
import { Button } from "@shared/ui/button";
import { ClosedForm } from "@shared/ui/closed-form";
import { CodeField } from "@shared/ui/code-field";
import { FailureAlert } from "@shared/ui/failure-alert";
import { NewCodeButton, NoEmailHelp } from "@shared/ui/new-code";
import {
  NewPasswordFields,
  NewPasswordRules,
} from "@shared/ui/new-password-fields";

import { PASSWORD_RESET_STRINGS } from "../config/strings";
import { changeFailed, sendingFailed } from "../model/failure-texts";
import type { PendingReset } from "../model/pending-reset";
import { useChangePassword, useSendCode } from "../model/requests";

const STRINGS = PASSWORD_RESET_STRINGS.change;
const CODE_STRINGS = SHARED_STRINGS.emailCode;

const isBlocked = (error: Error | null) =>
  error instanceof ApiError && error.code === ApiErrorCode.TooManyCodes;

export const ChangeForm = ({
  reset: { id, email },
  onNewCode,
  onChangeEmail,
}: {
  reset: PendingReset;
  onNewCode: (reset: PendingReset) => void;
  onChangeEmail: () => void;
}) => {
  const codeInput = useRef<HTMLInputElement>(null);
  const passwordInput = useRef<HTMLInputElement>(null);
  const confirmationInput = useRef<HTMLInputElement>(null);
  const [code, setCode] = useState("");
  const [length, setLength] = useState(0);
  const [isIncomplete, setIsIncomplete] = useState(false);
  const [passwordProblem, setPasswordProblem] = useState<PasswordProblem>();
  const [confirmationProblem, setConfirmationProblem] =
    useState<ConfirmationProblem>();
  const change = useChangePassword(id);
  const renew = useSendCode();
  const isBusy = change.isPending || renew.isPending;

  useEffect(() => {
    codeInput.current?.focus();
  }, []);

  /** Removes what the last request said. */
  const clearMessages = () => {
    change.reset();
    renew.reset();
    setIsIncomplete(false);
    setPasswordProblem(undefined);
    setConfirmationProblem(undefined);
  };

  const changeCode = (value: string) => {
    setCode(value);

    if (!isBusy) {
      change.reset();
      renew.reset();
      setIsIncomplete(false);
    }
  };

  const compare = () => {
    setConfirmationProblem(
      findConfirmationProblemWhileTyping(
        passwordInput.current?.value ?? "",
        confirmationInput.current?.value ?? "",
      ),
    );
  };

  const showRefusal = (error: Error) => {
    const refusedPassword = readPasswordProblem(error);
    setPasswordProblem(refusedPassword);

    if (codeProblem(error) !== undefined) {
      codeInput.current?.focus();
      codeInput.current?.select();
    } else if (refusedPassword !== undefined) {
      passwordInput.current?.focus();
    }
  };

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (isBusy) {
      return;
    }
    clearMessages();

    // Read from the fields, because a password manager can fill them without an event for React.
    const password = passwordInput.current?.value ?? "";
    const isCodeIncomplete = code.length < CODE_LENGTH;
    const foundProblem = findPasswordProblem(password);
    const foundConfirmationProblem = findConfirmationProblem(
      password,
      confirmationInput.current?.value ?? "",
    );
    setLength(passwordLength(password));
    setIsIncomplete(isCodeIncomplete);
    setPasswordProblem(foundProblem);
    setConfirmationProblem(foundConfirmationProblem);

    if (isCodeIncomplete) {
      codeInput.current?.focus();
    } else if (foundProblem !== undefined) {
      passwordInput.current?.focus();
    } else if (foundConfirmationProblem !== undefined) {
      confirmationInput.current?.focus();
    } else {
      change.mutate({ code, password }, { onError: showRefusal });
    }
  };

  const sendNewCode = () => {
    if (isBusy) {
      return;
    }
    clearMessages();
    renew.mutate(email, {
      onSuccess: (renewed) => {
        setCode("");
        codeInput.current?.focus();
        onNewCode({ id: renewed.id, email });
      },
    });
  };

  if (isBlocked(change.error) || isBlocked(renew.error)) {
    return (
      <ClosedForm
        texts={PASSWORD_RESET_STRINGS.failed.tooManyCodes}
        onAction={onChangeEmail}
      />
    );
  }

  const problem = isIncomplete
    ? CODE_STRINGS.incomplete
    : codeProblem(change.error);
  const isShownAtField =
    problem !== undefined || readPasswordProblem(change.error) !== undefined;

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {STRINGS.sentTo.before}{" "}
        <b className="font-semibold break-words text-foreground">{email}</b>{" "}
        {STRINGS.sentTo.after}
      </p>
      {renew.error !== null && (
        <FailureAlert texts={sendingFailed(renew.error)} />
      )}
      {change.error !== null && !isShownAtField && (
        <FailureAlert texts={changeFailed(change.error)} />
      )}
      <form
        method="post"
        noValidate
        onSubmit={submit}
        className="flex flex-col gap-3"
      >
        {/* Tells password managers whose password it is. */}
        <input
          type="email"
          name="email"
          autoComplete="username"
          value={email}
          readOnly
          hidden
        />
        <CodeField
          ref={codeInput}
          value={code}
          problem={problem}
          onChange={changeCode}
        />
        <NewPasswordFields
          passwordRef={passwordInput}
          confirmationRef={confirmationInput}
          label={STRINGS.password}
          hint={<NewPasswordRules length={length} problem={passwordProblem} />}
          problem={passwordProblem}
          confirmationProblem={confirmationProblem}
          length={length}
          onLengthChange={(changed) => {
            setLength(changed);
            setPasswordProblem(undefined);
          }}
          onChange={compare}
          isSending={change.isPending}
        />
        <Button
          type="submit"
          size="lg"
          aria-disabled={isBusy}
          className="aria-disabled:opacity-50"
        >
          {change.isPending ? STRINGS.submitting : STRINGS.submit}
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
