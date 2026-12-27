import { LockIcon, UsersIcon, WifiOffIcon } from "lucide-react";

import { ApiError, ApiErrorCode } from "../api";
import { PATHS, SHARED_STRINGS } from "../config";
import { Button } from "./button";
import { FailureAlert } from "./failure-alert";

const STRINGS = SHARED_STRINGS.failedChange;

/**
 * Stands next to the action that failed, and the screen stays as it is. The error only chooses the
 * text, its message is not shown. None of the texts offers to repeat the change with one click,
 * because it may have been saved although the answer was lost.
 *
 * `onReload` loads the version that is saved now and resets the mutation, which removes this alert.
 * The form decides what happens to typed values.
 */
export const ChangeFailedAlert = ({
  error,
  onReload,
}: {
  error: Error;
  onReload: () => void;
}) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.NotSignedIn:
      return (
        <FailureAlert
          icon={LockIcon}
          variant="warning"
          texts={STRINGS.notSignedIn}
          action={
            <Button asChild variant="outline" size="sm" className="mt-2">
              <a href={PATHS.signIn} target="_blank" rel="noreferrer">
                {STRINGS.notSignedIn.signIn}
              </a>
            </Button>
          }
        />
      );
    case ApiErrorCode.Forbidden:
      return (
        <FailureAlert
          icon={LockIcon}
          variant="default"
          texts={STRINGS.forbidden}
        />
      );
    case ApiErrorCode.EditConflict:
      return (
        <FailureAlert
          icon={UsersIcon}
          variant="warning"
          texts={STRINGS.editConflict}
          action={
            <Button
              // Inside a form it would send the refused change again.
              type="button"
              variant="outline"
              size="sm"
              className="mt-2"
              onClick={() => {
                onReload();
              }}
            >
              {STRINGS.editConflict.reload}
            </Button>
          }
        />
      );
    case ApiErrorCode.NotFound:
      return (
        <FailureAlert
          icon={LockIcon}
          variant="default"
          texts={STRINGS.notFound}
        />
      );
    case ApiErrorCode.ValidationError:
      return <FailureAlert texts={STRINGS.invalid} />;
    case ApiErrorCode.NetworkError:
      return <FailureAlert icon={WifiOffIcon} texts={STRINGS.lostConnection} />;
    default:
      return <FailureAlert texts={STRINGS.other} />;
  }
};
