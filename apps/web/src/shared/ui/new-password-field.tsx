import { CheckIcon } from "lucide-react";
import type { Ref } from "react";

import { SHARED_STRINGS } from "../config";
import {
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

/** Leaves out what the error already says, and praises no password that was refused. */
const Rules = ({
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

export const NewPasswordField = ({
  ref,
  label,
  problem,
  length,
  onLengthChange,
  isSending,
  defaultValue,
}: {
  ref: Ref<HTMLInputElement>;
  label: string;
  problem: PasswordProblem | undefined;
  /** From `passwordLength`. The form holds it, because it also reads what was filled in unseen. */
  length: number;
  onLengthChange: (length: number) => void;
  isSending: boolean;
  defaultValue?: string;
}) => (
  <Field
    ref={ref}
    label={label}
    hint={<Rules length={length} problem={problem} />}
    error={errorText(problem, length)}
    type="password"
    isSending={isSending}
    name="password"
    autoComplete="new-password"
    defaultValue={defaultValue}
    onChange={(event) => {
      onLengthChange(passwordLength(event.target.value));
    }}
  />
);
