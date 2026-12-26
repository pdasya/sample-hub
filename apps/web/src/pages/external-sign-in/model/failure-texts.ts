import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";

import { EXTERNAL_STEP_STRINGS } from "../config/strings";

const FAILED = EXTERNAL_STEP_STRINGS.failed;

const codeOf = (error: Error) =>
  error instanceof ApiError ? error.code : undefined;

export const isEnded = (error: Error) =>
  codeOf(error) === ApiErrorCode.ExternalSignInEnded;

/** Both send an email. */
export const confirmingFailed = (error: Error) => {
  switch (codeOf(error)) {
    case ApiErrorCode.TooManyAttempts:
      return SHARED_STRINGS.tooManyEmails;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};

export const linkingFailed = (error: Error) => {
  switch (codeOf(error)) {
    case ApiErrorCode.WrongCredentials:
      return FAILED.wrongPassword;
    case ApiErrorCode.TooManyAttempts:
      return FAILED.tooManyAttempts;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};
