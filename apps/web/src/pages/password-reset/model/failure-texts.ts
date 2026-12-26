import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";

import { PASSWORD_RESET_STRINGS } from "../config/strings";

const FAILED = PASSWORD_RESET_STRINGS.failed;

/** `tooMany` differs: there is one limit on emails and one on wrong codes. */
const failureTexts = (
  error: Error,
  tooMany: { title: string; explanation: string },
) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.TooManyAttempts:
      return tooMany;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};

export const sendingFailed = (error: Error) =>
  failureTexts(error, SHARED_STRINGS.tooManyEmails);

export const changeFailed = (error: Error) =>
  failureTexts(error, FAILED.tooManyCodes);
