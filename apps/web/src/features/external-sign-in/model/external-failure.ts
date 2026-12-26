import { ApiError, ApiErrorCode } from "@shared/api";

/** Why signing in with another service led back to the sign-in screen. */
export enum ExternalFailure {
  Cancelled = "cancelled",
  Ended = "ended",
  TooManyEmails = "tooManyEmails",
  LostConnection = "lostConnection",
  Other = "other",
}

const FAILURES = new Set<unknown>(Object.values(ExternalFailure));

export const toExternalFailure = (error: unknown) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.ExternalSignInEnded:
      return ExternalFailure.Ended;
    case ApiErrorCode.TooManyAttempts:
      return ExternalFailure.TooManyEmails;
    case ApiErrorCode.NetworkError:
      return ExternalFailure.LostConnection;
    default:
      return ExternalFailure.Other;
  }
};

/** Travels in the history entry to the sign-in screen. */
export const failureState = (failure: ExternalFailure) => ({
  externalFailure: failure,
});

export const readFailure = (state: unknown): ExternalFailure | undefined => {
  const { externalFailure } = (state ?? {}) as { externalFailure?: unknown };

  return FAILURES.has(externalFailure)
    ? (externalFailure as ExternalFailure)
    : undefined;
};
