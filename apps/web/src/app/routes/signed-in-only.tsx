import { useQuery } from "@tanstack/react-query";
import { Fragment, type ReactNode } from "react";
import { Navigate, useLocation } from "react-router";

import { ApiError, ApiErrorCode, sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { returnState } from "@shared/lib/return-state";
import { BarePage } from "@shared/ui/layout";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";

/**
 * Sends everyone else to the sign-in screen and back afterwards. It only chooses the screen: what a
 * person may see is checked by the API on every request.
 */
export const SignedInOnly = ({ children }: { children: ReactNode }) => {
  const location = useLocation();
  const { data, error, refetch } = useQuery(sessionQuery);

  if (error instanceof ApiError && error.code === ApiErrorCode.NotSignedIn) {
    return <Navigate to={PATHS.signIn} state={returnState(location)} replace />;
  }

  // A check that failed for another reason does not close a screen that is already open.
  if (data !== undefined) {
    // Another person starts with fresh screens, without what the previous one typed.
    return <Fragment key={data.id}>{children}</Fragment>;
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
