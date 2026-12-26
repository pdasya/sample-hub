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
import { AddressForm } from "./address-form";
import { LinkForm } from "./link-form";

const { address, confirm, link, noPassword, failed } = EXTERNAL_STEP_STRINGS;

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

  const goOn = (...step: Parameters<typeof pendingState>) => {
    void navigate(PATHS.finishExternalSignIn, {
      state: { ...returning, ...pendingState(...step) },
      replace: true,
    });
  };

  if (pending.step === "enter_address") {
    return (
      <AuthLayout>
        <PageHeading title={address.title} />
        <AddressForm
          initialValues={
            pending.entered ?? {
              name: pending.name ?? "",
              email: returning.email,
            }
          }
          entered={pending.entered}
          providerName={providerName}
          onCodeSent={(step, entered) => {
            goOn(step, pending.provider, entered);
          }}
          onLeave={backToSignIn}
        />
      </AuthLayout>
    );
  }

  if (pending.step === "enter_code") {
    const { entered, provider } = pending;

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
              goOn(step, provider);
            }
          }}
          onRenew={() => apiRequest("post", "/api/external-sign-in/code")}
          failureTexts={confirmingFailed}
          closed={{
            isClosed: isEnded,
            texts: failed.ended,
            onAction: backToSignIn,
          }}
          onChangeEmail={() => {
            if (entered === undefined) {
              backToSignIn();
            } else {
              goOn(
                { step: "enter_address", name: entered.name },
                provider,
                entered,
              );
            }
          }}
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
