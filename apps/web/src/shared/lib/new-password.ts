import { ApiError, ApiErrorCode } from "../api";

export enum PasswordProblem {
  TooShort,
  TooEasy,
  Invalid,
}

/** The code of the API for a password that is long enough, but easy to guess. */
enum DetailCode {
  WeakPassword = "weak_password",
}

const PASSWORD_MIN_LENGTH = 15;

/** Counts like the API: devices send "é" as one character or as two, and an emoji has two units. */
export const passwordLength = (password: string) =>
  Array.from(password.normalize("NFC")).length;

export const isLongEnough = (length: number) => length >= PASSWORD_MIN_LENGTH;

/** What can be seen without the API, which checks everything again and more. */
export const findPasswordProblem = (password: string) =>
  isLongEnough(passwordLength(password)) ? undefined : PasswordProblem.TooShort;

/** The details of a request that the API found wrong. Empty if it failed for another reason. */
export const readDetails = (error: Error | null) =>
  error instanceof ApiError && error.code === ApiErrorCode.ValidationError
    ? error.details
    : [];

/** What the API refused about the password. Undefined if it did not refuse it. */
export const readPasswordProblem = (error: Error | null) => {
  const detail = readDetails(error).find(
    ({ location }) => location[1] === "password",
  );

  if (detail === undefined) {
    return undefined;
  }

  return detail.code === (DetailCode.WeakPassword as string)
    ? PasswordProblem.TooEasy
    : PasswordProblem.Invalid;
};
