import { ApiError, ApiErrorCode } from "../api";
import { SHARED_STRINGS } from "../config";

/** What is wrong with the code itself. Undefined if the request failed for another reason. */
export const codeProblem = (error: Error | null) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.WrongCode:
      return SHARED_STRINGS.emailCode.wrong;
    case ApiErrorCode.CodeExpired:
      return SHARED_STRINGS.emailCode.expired;
    default:
      return undefined;
  }
};
