import { useQuery } from "@tanstack/react-query";
import { Fragment, type ReactNode, useState } from "react";
import { Navigate, useLocation } from "react-router";

import { ApiError, ApiErrorCode, sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { returnState } from "@shared/lib/return-state";
import { useHasUnsavedInput } from "@shared/lib/unsaved-input";
import { BarePage } from "@shared/ui/layout";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";

import { SignedOutCover } from "./signed-out-cover";

/**
 * Sends everyone else to the sign-in screen and back afterwards. A screen with unsaved input stays
 * open under a cover instead. It only chooses the screen: what a person may see is checked by the
 * API on every request.
 */
export const SignedInOnly = ({ children }: { children: ReactNode }) => {
  const location = useLocation();
  const { data, error, refetch } = useQuery(sessionQuery);
  const hasUnsavedInput = useHasUnsavedInput();
  const [shownId, setShownId] = useState(data?.id);

  if (data !== undefined && data.id !== shownId) {
    setShownId(data.id);
  }
  const isCovered =
    data === undefined && shownId !== undefined && hasUnsavedInput;

  // A check that failed for another reason does not close a screen that is already open.
  if (data !== undefined || isCovered) {
    return (
      <>
        {/* Another person starts with fresh screens, without what the previous one typed. */}
        <Fragment key={data?.id ?? shownId}>{children}</Fragment>
        <SignedOutCover
          isOpen={isCovered}
          onReturn={() => {
            void refetch();
          }}
        />
      </>
    );
  }

  if (error instanceof ApiError && error.code === ApiErrorCode.NotSignedIn) {
    return <Navigate to={PATHS.signIn} state={returnState(location)} replace />;
  }

  return (
    <BarePage>
      {error === null ? (
        <LoadingState />
      ) : (
        <LoadFailedState
          error={error}
          onRetry={() => {
            void refetch();
          }}
        />
      )}
    </BarePage>
  );
};
