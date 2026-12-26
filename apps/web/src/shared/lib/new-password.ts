import { readDetails } from "../api";

export enum PasswordProblem {
  TooShort,
  TooLong,
  TooEasy,
  Invalid,
}

/** The codes of the API that have a text of their own. */
enum DetailCode {
  TooLong = "too_long",
  /** Long enough, but easy to guess. */
  WeakPassword = "weak_password",
}

const PASSWORD_MIN_LENGTH = 15;
const PASSWORD_MAX_LENGTH = 1024;

/** Counts like the API: devices send "é" as one character or as two, and an emoji has two units. */
export const passwordLength = (password: string) =>
  Array.from(password.normalize("NFC")).length;

export const isLongEnough = (length: number) => length >= PASSWORD_MIN_LENGTH;

/** What can be seen without the API, which checks everything again and more. */
export const findPasswordProblem = (password: string) => {
  const length = passwordLength(password);

  if (!isLongEnough(length)) {
    return PasswordProblem.TooShort;
  }

  return length > PASSWORD_MAX_LENGTH ? PasswordProblem.TooLong : undefined;
};

/** What the API refused about the password. Undefined if it did not refuse it. */
export const readPasswordProblem = (error: Error | null) => {
  const detail = readDetails(error).find(
    ({ location }) => location[1] === "password",
  );

  switch (detail?.code) {
    case undefined:
      return undefined;
    case DetailCode.WeakPassword:
      return PasswordProblem.TooEasy;
    case DetailCode.TooLong:
      return PasswordProblem.TooLong;
    default:
      return PasswordProblem.Invalid;
  }
};
