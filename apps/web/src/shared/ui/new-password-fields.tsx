import { CheckIcon } from "lucide-react";
import type { ReactNode, Ref } from "react";

import { SHARED_STRINGS } from "../config";
import {
  ConfirmationProblem,
  isLongEnough,
  isTooLong,
  passwordLength,
  PasswordProblem,
} from "../lib/new-password";
import { Field } from "./field";

const STRINGS = SHARED_STRINGS.newPassword;

/** Refused for its content, so its length is no reason for praise. */
const isUnusable = (problem: PasswordProblem | undefined) =>
  problem === PasswordProblem.TooEasy || problem === PasswordProblem.Invalid;

/** The text about the length follows the typing and goes away when it is right. */
const errorText = (problem: PasswordProblem | undefined, length: number) => {
  switch (problem) {
    case undefined:
      return undefined;
    case PasswordProblem.TooShort:
      return isLongEnough(length) ? undefined : STRINGS.tooShort(length);
    case PasswordProblem.TooLong:
      return isTooLong(length) ? STRINGS.tooLong : undefined;
    case PasswordProblem.TooEasy:
      return STRINGS.tooEasy;
    default:
      return STRINGS.invalid;
  }
};

const confirmationError = (problem: ConfirmationProblem | undefined) => {
  if (problem === undefined) {
    return undefined;
  }

  return problem === ConfirmationProblem.Missing
    ? STRINGS.confirmMissing
    : STRINGS.confirmDifferent;
};

/** Leaves out what the error already says, and praises no password that was refused. */
export const NewPasswordRules = ({
  length,
  problem,
}: {
  length: number;
  problem: PasswordProblem | undefined;
}) => (
  <>
    {isLongEnough(length) && !isTooLong(length) && !isUnusable(problem) && (
      <p className="m-0 flex items-center gap-1 text-success-foreground">
        <CheckIcon aria-hidden="true" className="size-3 flex-none" />
        {STRINGS.longEnough}
      </p>
    )}
    {!isLongEnough(length) && problem !== PasswordProblem.TooShort && (
      <p className="m-0">{STRINGS.length}</p>
    )}
    <p className="m-0">{STRINGS.notEmail}</p>
  </>
);

/** A new password, typed twice. The form compares them when it is sent. */
export const NewPasswordFields = ({
  passwordRef,
  confirmationRef,
  label,
  hint,
  problem,
  confirmationProblem,
  length,
  onLengthChange,
  onChange,
  isSending,
  defaultValue,
}: {
  passwordRef: Ref<HTMLInputElement>;
  confirmationRef: Ref<HTMLInputElement>;
  label: string;
  hint?: ReactNode;
  problem: PasswordProblem | undefined;
  confirmationProblem: ConfirmationProblem | undefined;
  /** From `passwordLength`. The form holds it, because it also reads what was filled in unseen. */
  length: number;
  onLengthChange: (length: number) => void;
  /** After each change of either field: what was said about the two is out of date. */
  onChange: () => void;
  isSending: boolean;
  defaultValue?: string;
}) => {
  const shared = {
    type: "password",
    isSending,
    autoComplete: "new-password",
    defaultValue,
  };

  return (
    <>
      <Field
        {...shared}
        ref={passwordRef}
        label={label}
        hint={hint}
        error={errorText(problem, length)}
        name="password"
        onChange={(event) => {
          onLengthChange(passwordLength(event.target.value));
          onChange();
        }}
      />
      <Field
        {...shared}
        ref={confirmationRef}
        label={STRINGS.confirm}
        error={confirmationError(confirmationProblem)}
        name="password-confirmation"
        onChange={onChange}
      />
    </>
  );
};
