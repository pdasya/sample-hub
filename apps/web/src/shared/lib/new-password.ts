import { readDetails } from "../api";

export enum PasswordProblem {
  TooShort,
  TooLong,
  TooEasy,
  WellKnown,
  Invalid,
}

export enum ConfirmationProblem {
  Missing,
  Different,
}

/** The codes of the API for a password that is long enough, but easy to guess. */
enum DetailCode {
  WeakPassword = "weak_password",
  KnownPassword = "known_password",
}

const PASSWORD_MIN_LENGTH = 15;
const PASSWORD_MAX_LENGTH = 1024;

/** Counts like the API: devices send "é" as one character or as two, and an emoji has two units. */
export const passwordLength = (password: string) =>
  Array.from(password.normalize("NFC")).length;

export const isLongEnough = (length: number) => length >= PASSWORD_MIN_LENGTH;

export const isTooLong = (length: number) => length > PASSWORD_MAX_LENGTH;

/** What can be seen without the API, which checks everything again and more. */
export const findPasswordProblem = (password: string) => {
  const length = passwordLength(password);

  if (!isLongEnough(length)) {
    return PasswordProblem.TooShort;
  }

  return isTooLong(length) ? PasswordProblem.TooLong : undefined;
};

/** Undefined while the password itself has to change, because then both are typed again. */
export const findConfirmationProblem = (
  password: string,
  confirmation: string,
) => {
  if (
    findPasswordProblem(password) !== undefined ||
    password.normalize("NFC") === confirmation.normalize("NFC")
  ) {
    return undefined;
  }

  return confirmation === ""
    ? ConfirmationProblem.Missing
    : ConfirmationProblem.Different;
};

/** Says nothing about a beginning that matches, because the rest may still be typed. */
export const findConfirmationProblemWhileTyping = (
  password: string,
  confirmation: string,
) =>
  password.normalize("NFC").startsWith(confirmation.normalize("NFC"))
    ? undefined
    : findConfirmationProblem(password, confirmation);

/** What the API refused about the password. Undefined if it did not refuse it. */
export const readPasswordProblem = (error: Error | null) => {
  const detail = readDetails(error).find(
    ({ location }) => location[1] === "password",
  );

  if (detail === undefined) {
    return undefined;
  }

  switch (detail.code) {
    case DetailCode.WeakPassword as string:
      return PasswordProblem.TooEasy;
    case DetailCode.KnownPassword as string:
      return PasswordProblem.WellKnown;
    default:
      return PasswordProblem.Invalid;
  }
};
