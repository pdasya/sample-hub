import { useQuery } from "@tanstack/react-query";
import { CheckIcon } from "lucide-react";
import { Link, Navigate, useLocation } from "react-router";

import { sessionQuery } from "@/shared/api";
import { PATHS, SHARED_STRINGS } from "@/shared/config";
import { AppLogo } from "@/shared/ui/app-logo";
import { PageHeading } from "@/shared/ui/layout";
import { LoadingState } from "@/shared/ui/screen-states";

import { SIGN_IN_STRINGS } from "../config/strings";
import { readReturnPath } from "../model/return-path";
import { SignInForm } from "./sign-in-form";

const ABOUT = SIGN_IN_STRINGS.about;

/** On a narrow screen only the name stays, so that the form is not pushed out of sight. */
const AboutPanel = () => (
  <section
    aria-label={ABOUT.label}
    className="flex flex-col justify-between gap-8 bg-primary px-4 py-3 text-primary-foreground lg:w-2/5 lg:max-w-150 lg:flex-none lg:p-12"
  >
    <div className="flex items-center gap-2.5">
      <AppLogo className="bg-primary-foreground text-primary" />
      <span className="text-base font-semibold">{SHARED_STRINGS.appName}</span>
    </div>
    <div className="hidden max-w-110 flex-col gap-4 lg:flex">
      <p className="m-0 text-[34px] leading-[1.15] font-semibold tracking-[-0.02em]">
        {ABOUT.slogan}
      </p>
      <p className="m-0 text-[15px] text-(--color-zinc-300)">
        {ABOUT.explanation}
      </p>
      <ul className="m-0 flex list-none flex-col gap-2 p-0 text-(--color-zinc-200)">
        {ABOUT.points.map((point) => (
          <li key={point} className="flex items-center gap-2.5">
            <CheckIcon
              aria-hidden="true"
              className="size-4 flex-none text-(--success-border)"
            />
            {point}
          </li>
        ))}
      </ul>
    </div>
    <div className="hidden lg:block" />
  </section>
);

export const SignInPage = () => {
  const location = useLocation();
  const { isSuccess, isFetched } = useQuery(sessionQuery);

  // Also after signing in with the form or in another tab.
  if (isSuccess) {
    return <Navigate to={readReturnPath(location.state)} replace />;
  }

  return (
    <div className="flex min-h-dvh flex-col bg-(--color-zinc-50) lg:flex-row">
      <AboutPanel />
      <main className="flex min-w-0 flex-1 justify-center px-4 py-10 lg:items-center lg:px-6 lg:py-12">
        <div className="flex w-full max-w-100 flex-col gap-5">
          <PageHeading title={SIGN_IN_STRINGS.title} />
          {/* Not `isPending`: it is true again during every later check, and the form would lose
              what was typed. */}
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
        </div>
      </main>
    </div>
  );
};
