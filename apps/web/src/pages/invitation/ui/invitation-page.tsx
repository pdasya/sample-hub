import { useQuery } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useParams } from "react-router";

import { ApiError, ApiErrorCode, type Schema, sessionQuery } from "@shared/api";
import { BarePage } from "@shared/ui/layout";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { INVITATION_STRINGS } from "../config/strings";
import { invitationQuery, useAnswer } from "../model/answer";
import { AnswerForm } from "./answer-form";
import { ClosedInvitation } from "./closed-invitation";
import { InvitationSummary } from "./invitation-summary";
import { OtherAccount } from "./other-account";
import { SignInFirst } from "./sign-in-first";

const hasCode = (error: Error | null, ...codes: ApiErrorCode[]) =>
  error instanceof ApiError && codes.includes(error.code);

/** A link that was cut off holds no valid id, which the API reports as a wrong value. */
const isBrokenLink = (error: Error) =>
  hasCode(error, ApiErrorCode.NotFound, ApiErrorCode.ValidationError);

const CLOSED_TEXTS = {
  ...INVITATION_STRINGS.ended,
  // Never happens: an open invitation has details.
  open: INVITATION_STRINGS.brokenLink,
};

const isSameAddress = (one: string, other: string) =>
  one.toLowerCase() === other.toLowerCase();

const NextStep = ({
  invitation,
  account,
  answer,
}: {
  invitation: Schema<"InvitationDetails">;
  account: Schema<"CurrentAccount"> | undefined;
  answer: ReturnType<typeof useAnswer>;
}) => {
  if (account === undefined) {
    return <SignInFirst email={invitation.email} />;
  }

  return isSameAddress(account.email, invitation.email) ? (
    <AnswerForm account={account} answer={answer} />
  ) : (
    <OtherAccount invitedEmail={invitation.email} account={account} />
  );
};

/** The invitation and who is signed in, both needed before anything can be shown. */
const usePageData = (id: string) => {
  const invitation = useQuery(invitationQuery(id));
  const session = useQuery(sessionQuery);
  const sessionError =
    session.data === undefined &&
    !hasCode(session.error, ApiErrorCode.NotSignedIn)
      ? session.error
      : null;

  return {
    invitation: invitation.data,
    account: session.data,
    error:
      invitation.data === undefined
        ? (invitation.error ?? sessionError)
        : sessionError,
    // Not `isPending` of the session: it is true again during every later check.
    isLoading: invitation.data === undefined || !session.isFetched,
    retry: () => {
      void invitation.refetch();
      void session.refetch();
    },
  };
};

export const InvitationPage = () => {
  const { invitationId = "" } = useParams();
  const { invitation, account, error, isLoading, retry } =
    usePageData(invitationId);
  const answer = useAnswer(invitationId);
  const title = useRef<HTMLHeadingElement>(null);
  const view = isLoading
    ? undefined
    : `${invitation?.state ?? ""} ${account?.id ?? ""}`;

  // After an answer or signing out, the button that had the focus is gone. The title comes before
  // everything that a person should know before the next step.
  useEffect(() => {
    if (view !== undefined) {
      title.current?.focus();
    }
  }, [view]);

  if (error !== null) {
    return (
      <AuthLayout>
        {isBrokenLink(error) ? (
          <ClosedInvitation texts={INVITATION_STRINGS.brokenLink} />
        ) : (
          <LoadFailedState error={error} onRetry={retry} />
        )}
      </AuthLayout>
    );
  }

  if (isLoading || invitation === undefined) {
    return (
      <BarePage>
        <LoadingState />
      </BarePage>
    );
  }

  return (
    <AuthLayout>
      {invitation.details === null ? (
        <ClosedInvitation
          titleRef={title}
          texts={CLOSED_TEXTS[invitation.state]}
        />
      ) : (
        <>
          <InvitationSummary titleRef={title} invitation={invitation.details} />
          <NextStep
            invitation={invitation.details}
            account={account}
            answer={answer}
          />
        </>
      )}
    </AuthLayout>
  );
};
