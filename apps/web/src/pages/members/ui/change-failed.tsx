import { ApiError, ApiErrorCode } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";
import { FailureAlert } from "@shared/ui/failure-alert";

import { MEMBERS_STRINGS } from "../config/strings";

const ownTexts = (error: Error) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.LastOwner:
      return MEMBERS_STRINGS.lastOwner;
    case ApiErrorCode.AlreadyMember:
      return MEMBERS_STRINGS.invite.alreadyMember;
    case ApiErrorCode.TooManyInvitations:
      return MEMBERS_STRINGS.invite.tooMany;
    case ApiErrorCode.TooManyAttempts:
      return SHARED_STRINGS.tooManyEmails;
    default:
      return undefined;
  }
};

/** The refusals that only this screen gets, and the usual ones. */
export const ChangeFailed = ({
  error,
  onReload,
}: {
  error: Error | null;
  onReload: () => void;
}) => {
  if (error === null) {
    return null;
  }
  const texts = ownTexts(error);

  return texts === undefined ? (
    <ChangeFailedAlert error={error} onReload={onReload} />
  ) : (
    <FailureAlert texts={texts} />
  );
};
