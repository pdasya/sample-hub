import { ApiError, ApiErrorCode } from "@shared/api";

import { SIGN_UP_STRINGS } from "../config/strings";

const FAILED = SIGN_UP_STRINGS.failed;

export const failureTexts = (error: Error) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.TooManyAttempts:
      return FAILED.tooManyEmails;
    case ApiErrorCode.NotFound:
      return FAILED.signUpGone;
    case ApiErrorCode.NetworkError:
      return FAILED.lostConnection;
    default:
      return FAILED.other;
  }
};
