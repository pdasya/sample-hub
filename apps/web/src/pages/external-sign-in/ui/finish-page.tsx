import { useQuery, useQueryClient } from "@tanstack/react-query";
import { Navigate, useLocation, useNavigate } from "react-router";

import { PROVIDER_NAMES } from "@features/external-sign-in";
import {
  apiRequest,
  type Schema,
  sessionQuery,
  startSession,
} from "@shared/api";
import { PATHS } from "@shared/config";
import { readReturnState } from "@shared/lib/return-state";
import { ClosedForm } from "@shared/ui/closed-form";
import { EmailCodeForm } from "@shared/ui/email-code-form";
import { BarePage, PageHeading } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { EXTERNAL_STEP_STRINGS } from "../config/strings";
import { confirmingFailed, isEnded } from "../model/failure-texts";
import { pendingState, readPendingStep } from "../model/pending-step";
import { LinkForm } from "./link-form";

const { confirm, link, noPassword, failed } = EXTERNAL_STEP_STRINGS;

/** What is left after another service has said who the person is. */
export const FinishPage = () => {
  const { state } = useLocation();
  const navigate = useNavigate();
  const queryClient = useQueryClient();
  const { data: account, isFetched } = useQuery(sessionQuery);
  const returning = readReturnState(state);
  const pending = readPendingStep(state);

  if (account !== undefined) {
    return <Navigate to={returning.returnPath} replace />;
  }

  if (pending === undefined) {
    return <Navigate to={PATHS.signIn} replace />;
  }

  if (!isFetched) {
    return (
      <BarePage>
        <LoadingState />
      </BarePage>
    );
  }

  const providerName = PROVIDER_NAMES[pending.provider];

  const backToSignIn = () => {
    void navigate(PATHS.signIn, { state: returning, replace: true });
  };

  const signIn = (step: Schema<"SignedInStep">) =>
    startSession(queryClient, step.account);

  if (pending.step === "enter_code") {
    return (
      <AuthLayout>
        <PageHeading title={confirm.title} />
        <EmailCodeForm
          email={pending.email}
          explanation={confirm.explanation(providerName)}
          onConfirm={async (code) => {
            const step = await apiRequest(
              "post",
              "/api/external-sign-in/confirmation",
              { body: { code } },
            );

            if (step.step === "signed_in") {
              await signIn(step);
            }

            return step;
          }}
          onConfirmed={(step) => {
            if (step.step === "link_account") {
              void navigate(PATHS.finishExternalSignIn, {
                state: {
                  ...returning,
                  ...pendingState(step, pending.provider),
                },
                replace: true,
              });
            }
          }}
          onRenew={() => apiRequest("post", "/api/external-sign-in/code")}
          failureTexts={confirmingFailed}
          closed={{ isClosed: isEnded, texts: failed.ended }}
          onChangeEmail={backToSignIn}
        />
      </AuthLayout>
    );
  }

  return (
    <AuthLayout>
      <PageHeading title={link.title} />
      {pending.has_password ? (
        <LinkForm
          email={pending.email}
          providerName={providerName}
          returning={returning}
          onLinked={signIn}
          onLeave={backToSignIn}
        />
      ) : (
        <ClosedForm
          texts={{
            ...noPassword,
            explanation: noPassword.explanation(pending.email),
          }}
          onAction={backToSignIn}
        />
      )}
    </AuthLayout>
  );
};
