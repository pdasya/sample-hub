import type { Ref } from "react";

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

/** Follows the typing. An empty field is only wrong once the form was sent. */
const errorText = (problem: PasswordProblem | undefined, length: number) => {
  if (isTooLong(length)) {
    return STRINGS.tooLong;
  }

  if (!isLongEnough(length)) {
    return length > 0 || problem === PasswordProblem.TooShort
      ? STRINGS.tooShort(length)
      : undefined;
  }

  switch (problem) {
    case PasswordProblem.TooEasy:
      return STRINGS.tooEasy;
    case PasswordProblem.WellKnown:
      return STRINGS.wellKnown;
    case PasswordProblem.Invalid:
      return STRINGS.invalid;
    default:
      return undefined;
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

/** A new password, typed twice. */
export const NewPasswordFields = ({
  passwordRef,
  confirmationRef,
  label,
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
  problem: PasswordProblem | undefined;
  confirmationProblem: ConfirmationProblem | undefined;
  /** From `passwordLength`. The form holds it, because it also reads what was filled in unseen. */
  length: number;
  /** What the API said about the password is then out of date. */
  onLengthChange: (length: number) => void;
  /** After each change of either field, to compare the two again. */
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
