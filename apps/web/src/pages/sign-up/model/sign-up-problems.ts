import { ApiError, ApiErrorCode, type Schema } from "@shared/api";

type SignUpValues = Schema<"SignUpRequest">;

export enum Problem {
  Missing,
  TooShort,
  TooEasy,
  Invalid,
}

/** What is wrong with each field. A field that is fine is left out. */
export type SignUpProblems = Partial<Record<keyof SignUpValues, Problem>>;

/** The code of the API for a password that is long enough, but easy to guess. */
enum DetailCode {
  WeakPassword = "weak_password",
}

const PASSWORD_MIN_LENGTH = 15;

/** Catches slips. Which addresses are accepted is decided by the API. */
const EMAIL_PATTERN = /^[^\s@]+@[^\s@]+\.[^\s@]+$/;

/** Counts like the API: devices send "é" as one character or as two, and an emoji has two units. */
export const passwordLength = (password: string) =>
  Array.from(password.normalize("NFC")).length;

export const isLongEnough = (length: number) => length >= PASSWORD_MIN_LENGTH;

/** What can be seen without the API, which checks everything again and more. */
export const findProblems = ({
  name,
  email,
  password,
}: SignUpValues): SignUpProblems => ({
  ...(name === "" && { name: Problem.Missing }),
  ...(!EMAIL_PATTERN.test(email) && { email: Problem.Invalid }),
  ...(!isLongEnough(passwordLength(password)) && {
    password: Problem.TooShort,
  }),
});

const FIELDS = ["name", "email", "password"] as const;

/** The fields that the API refused. Empty if the request failed for another reason. */
export const readProblems = (error: Error): SignUpProblems => {
  if (
    !(error instanceof ApiError) ||
    error.code !== ApiErrorCode.ValidationError
  ) {
    return {};
  }
  const problems: SignUpProblems = {};

  for (const { location, code } of error.details) {
    const field = FIELDS.find((name) => location[1] === name);

    if (field !== undefined) {
      problems[field] =
        code === (DetailCode.WeakPassword as string)
          ? Problem.TooEasy
          : Problem.Invalid;
    }
  }

  return problems;
};
