import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, useLocation } from "react-router";

import {
  ExternalFailureAlert,
  ProviderButtons,
  readFailure,
  useProviders,
} from "@features/external-sign-in";
import { sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { readReturnState } from "@shared/lib/return-state";
import { BarePage, PageHeading } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { SIGN_IN_STRINGS } from "../config/strings";
import { SignInForm } from "./sign-in-form";

export const SignInPage = () => {
  const { state } = useLocation();
  const returning = readReturnState(state);
  const failure = readFailure(state);
  const { isReady: areProvidersKnown } = useProviders();
  const { data: account, isFetched } = useQuery(sessionQuery);

  // Not `isSuccess`: a later check that failed without an answer does not sign anyone out.
  // Also after signing in with the form or in another tab.
  if (account !== undefined) {
    return <Navigate to={returning.returnPath} replace />;
  }

  // A signed-in person who comes back here in the history must not see the form for a moment. Not
  // `isPending`: it is true again during every later check, and the form would lose what was typed.
  if (!isFetched || !areProvidersKnown) {
    return (
      <BarePage>
        <LoadingState />
      </BarePage>
    );
  }

  return (
    <AuthLayout>
      <PageHeading title={SIGN_IN_STRINGS.title} />
      {failure !== undefined && <ExternalFailureAlert failure={failure} />}
      <ProviderButtons returning={returning} />
      <SignInForm returning={returning} />
      <p className="m-0 text-center text-(--color-zinc-600)">
        {SIGN_IN_STRINGS.noAccount}{" "}
        <Link
          to={PATHS.signUp}
          state={returning}
          className="font-medium text-foreground underline"
        >
          {SIGN_IN_STRINGS.signUp}
        </Link>
      </p>
    </AuthLayout>
  );
};
