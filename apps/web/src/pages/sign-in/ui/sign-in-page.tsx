import { useQuery } from "@tanstack/react-query";
import { Link, Navigate, useLocation } from "react-router";

import { sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { PageHeading } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { SIGN_IN_STRINGS } from "../config/strings";
import { readReturnPath } from "../model/return-path";
import { SignInForm } from "./sign-in-form";

export const SignInPage = () => {
  const location = useLocation();
  const { isSuccess, isFetched } = useQuery(sessionQuery);

  // Also after signing in with the form or in another tab.
  if (isSuccess) {
    return <Navigate to={readReturnPath(location.state)} replace />;
  }

  return (
    <AuthLayout>
      <PageHeading title={SIGN_IN_STRINGS.title} />
      {/* Not `isPending`: it is true again during every later check, and the form would lose what
          was typed. */}
      {isFetched ? <SignInForm /> : <LoadingState />}
      <p className="m-0 text-center text-(--color-zinc-600)">
        {SIGN_IN_STRINGS.noAccount}{" "}
        <Link
          to={PATHS.signUp}
          className="font-medium text-foreground underline"
        >
          {SIGN_IN_STRINGS.signUp}
        </Link>
      </p>
    </AuthLayout>
  );
};
