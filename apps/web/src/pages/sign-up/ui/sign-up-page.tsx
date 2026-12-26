import { useQuery } from "@tanstack/react-query";
import { useState } from "react";
import { Link, Navigate, useLocation, useNavigate } from "react-router";

import { ProviderButtons, useProviders } from "@features/external-sign-in";
import { type Schema, sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { readReturnState } from "@shared/lib/return-state";
import { BarePage, PageHeading } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { SIGN_UP_STRINGS } from "../config/strings";
import { pendingState, readPendingSignUp } from "../model/pending-sign-up";
import { ConfirmForm } from "./confirm-form";
import { SignUpForm } from "./sign-up-form";

export const SignUpPage = () => {
  const location = useLocation();
  const navigate = useNavigate();
  const { data: account, isFetched } = useQuery(sessionQuery);
  const { isReady: areProvidersKnown } = useProviders();
  const returning = readReturnState(location.state);
  // Kept here for the way back from the code to the form.
  const [typed, setTyped] = useState<Schema<"SignUpRequest">>({
    name: "",
    email: returning.email,
    password: "",
  });
  const pending = readPendingSignUp(location.state);

  // Not `isSuccess`: a later check that failed without an answer does not sign anyone out.
  // Also after entering the code, or after signing in in another tab.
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

  const askForCode = (id: string, values: Schema<"SignUpRequest">) => {
    setTyped(values);
    void navigate(PATHS.signUp, {
      state: { ...returning, ...pendingState({ id, email: values.email }) },
    });
  };

  const renderForm = () =>
    pending === undefined ? (
      <>
        <ProviderButtons returning={returning} />
        <SignUpForm initialValues={typed} onCodeSent={askForCode} />
      </>
    ) : (
      <ConfirmForm
        key={pending.id}
        signUp={pending}
        onChangeEmail={() => {
          void navigate(PATHS.signUp, { state: returning, replace: true });
        }}
      />
    );

  return (
    <AuthLayout>
      <PageHeading
        title={
          pending === undefined
            ? SIGN_UP_STRINGS.title
            : SIGN_UP_STRINGS.confirm.title
        }
      />
      {renderForm()}
      <p className="m-0 text-center text-(--color-zinc-600)">
        {SIGN_UP_STRINGS.haveAccount}{" "}
        <Link
          to={PATHS.signIn}
          state={returning}
          className="font-medium text-foreground underline"
        >
          {SIGN_UP_STRINGS.signIn}
        </Link>
      </p>
    </AuthLayout>
  );
};
