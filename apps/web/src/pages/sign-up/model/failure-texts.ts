import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";

import { SIGN_UP_STRINGS } from "../config/strings";

const FAILED = SIGN_UP_STRINGS.failed;

export const failureTexts = (error: Error) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.TooManyAttempts:
      return SHARED_STRINGS.tooManyEmails;
    case ApiErrorCode.NotFound:
      return FAILED.signUpGone;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};
