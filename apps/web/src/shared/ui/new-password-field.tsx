import { CheckIcon } from "lucide-react";
import type { Ref } from "react";

import { SHARED_STRINGS } from "../config";
import {
  isLongEnough,
  passwordLength,
  PasswordProblem,
} from "../lib/new-password";
import { Field } from "./field";

const STRINGS = SHARED_STRINGS.newPassword;

/** The text about the length follows the typing and goes away when the password is long enough. */
const errorText = (problem: PasswordProblem | undefined, length: number) => {
  switch (problem) {
    case undefined:
      return undefined;
    case PasswordProblem.TooShort:
      return isLongEnough(length) ? undefined : STRINGS.tooShort(length);
    case PasswordProblem.TooEasy:
      return STRINGS.tooEasy;
    default:
      return STRINGS.invalid;
  }
};

/** Leaves out the rule about the length while the error says the same. */
const Rules = ({
  length,
  isTooShortShown,
}: {
  length: number;
  isTooShortShown: boolean;
}) => (
  <>
    {isLongEnough(length) && (
      <p className="m-0 flex items-center gap-1 text-success-foreground">
        <CheckIcon aria-hidden="true" className="size-3 flex-none" />
        {STRINGS.longEnough}
      </p>
    )}
    {!isLongEnough(length) && !isTooShortShown && (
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
    hint={
      <Rules
        length={length}
        isTooShortShown={problem === PasswordProblem.TooShort}
      />
    }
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
