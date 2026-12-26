import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";

import { PASSWORD_RESET_STRINGS } from "../config/strings";

const FAILED = PASSWORD_RESET_STRINGS.failed;

const codeOf = (error: Error) =>
  error instanceof ApiError ? error.code : undefined;

export const sendingFailed = (error: Error) => {
  switch (codeOf(error)) {
    case ApiErrorCode.TooManyAttempts:
      return SHARED_STRINGS.tooManyEmails;
    case ApiErrorCode.TooManyCodes:
      return FAILED.tooManyCodes;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};

/** The password can have been changed although the answer was lost. */
export const changeFailed = (error: Error) => {
  switch (codeOf(error)) {
    case ApiErrorCode.TooManyCodes:
      return FAILED.tooManyCodes;
    case ApiErrorCode.NetworkError:
      return FAILED.lostConnection;
    default:
      return FAILED.other;
  }
};
