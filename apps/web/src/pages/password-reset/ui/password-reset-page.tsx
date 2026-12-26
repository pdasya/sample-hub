import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";

import { sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { readReturnState } from "@shared/lib/return-state";
import { BarePage, PageHeading } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { PASSWORD_RESET_STRINGS } from "../config/strings";
import {
  type PendingReset,
  pendingState,
  readPendingReset,
} from "../model/pending-reset";
import { ChangeForm } from "./change-form";
import { RequestForm } from "./request-form";

export const PasswordResetPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { data: account, isFetched } = useQuery(sessionQuery);
  const returning = readReturnState(location.state);
  // Kept here for the way back from the code to the address.
  const [typedEmail, setTypedEmail] = useState(returning.email);
  const pending = readPendingReset(location.state);

  // Not `isSuccess`: a later check that failed without an answer does not sign anyone out.
  // Also after saving the new password, or after signing in in another tab.
  if (account !== undefined) {
    return <Navigate to={returning.returnPath} replace />;
  }

  // Not `isPending`: it is true again during every later check, and what was typed would be lost.
  if (!isFetched) {
    return (
      <BarePage>
        <LoadingState />
      </BarePage>
    );
  }

  const askForCode = (reset: PendingReset, replace: boolean) => {
    setTypedEmail(reset.email);
    void navigate(PATHS.resetPassword, {
      state: { ...returning, ...pendingState(reset) },
      replace,
    });
  };

  const renderForm = () =>
    pending === undefined ? (
      <RequestForm
        initialEmail={typedEmail}
        onCodeSent={(reset) => {
          askForCode(reset, false);
        }}
      />
    ) : (
      // Without a key: a new code changes the id, and the typed password stays.
      <ChangeForm
        reset={pending}
        onNewCode={(reset) => {
          askForCode(reset, true);
        }}
        onChangeEmail={() => {
          setTypedEmail(pending.email);
          void navigate(PATHS.resetPassword, {
            state: returning,
            replace: true,
          });
        }}
      />
    );

  return (
    <AuthLayout>
      <PageHeading
        title={
          pending === undefined
            ? PASSWORD_RESET_STRINGS.title
            : PASSWORD_RESET_STRINGS.change.title
        }
      />
      {renderForm()}
      <p className="m-0 text-center">
        <Link
          to={PATHS.signIn}
          state={returning}
          className="font-medium text-foreground underline"
        >
          {PASSWORD_RESET_STRINGS.backToSignIn}
        </Link>
      </p>
    </AuthLayout>
  );
};
