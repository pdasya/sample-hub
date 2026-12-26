import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";

import { INVITATION_STRINGS } from "../config/strings";

export const failureTexts = (error: Error) =>
  error instanceof ApiError && error.code === ApiErrorCode.NetworkError
    ? SHARED_STRINGS.states.lostConnection
    : INVITATION_STRINGS.failed;
