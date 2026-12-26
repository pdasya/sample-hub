import { useQuery } from "@tanstack/react-query";
import { useParams } from "react-router";

import {
  ApiError,
  ApiErrorCode,
  apiQuery,
  type Schema,
  sessionQuery,
} from "@shared/api";
import { BarePage } from "@shared/ui/layout";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";
import { AuthLayout } from "@widgets/auth-layout";

import { INVITATION_STRINGS } from "../config/strings";
import { AnswerForm } from "./answer-form";
import { ClosedInvitation } from "./closed-invitation";
import { InvitationSummary } from "./invitation-summary";
import { OtherAccount } from "./other-account";
import { SignInFirst } from "./sign-in-first";

/** A link that was cut off holds no valid id, which the API reports as a wrong value. */
const isBrokenLink = (error: Error) =>
  error instanceof ApiError &&
  (error.code === ApiErrorCode.NotFound ||
    error.code === ApiErrorCode.ValidationError);

const CLOSED_TEXTS = {
  ...INVITATION_STRINGS.ended,
  // Never happens: an open invitation has details.
  open: INVITATION_STRINGS.brokenLink,
};

const isSameAddress = (one: string, other: string) =>
  one.toLowerCase() === other.toLowerCase();

const NextStep = ({
  id,
  invitation,
  account,
}: {
  id: string;
  invitation: Schema<"InvitationDetails">;
  account: Schema<"CurrentAccount"> | undefined;
}) => {
  if (account === undefined) {
    return <SignInFirst email={invitation.email} />;
  }

  return isSameAddress(account.email, invitation.email) ? (
    <AnswerForm id={id} account={account} />
  ) : (
    <OtherAccount invitedEmail={invitation.email} account={account} />
  );
};

export const InvitationPage = () => {
  const { invitationId = "" } = useParams();
  const { data, error, refetch } = useQuery(
    apiQuery("/api/invitations/{invitation_id}", {
      params: { path: { invitation_id: invitationId } },
    }),
  );
  const { data: account, isFetched } = useQuery(sessionQuery);

  if (data === undefined && error !== null) {
    return (
      <AuthLayout>
        {isBrokenLink(error) ? (
          <ClosedInvitation texts={INVITATION_STRINGS.brokenLink} />
        ) : (
          <LoadFailedState
            error={error}
            onRetry={() => {
              void refetch();
            }}
          />
        )}
      </AuthLayout>
    );
  }

  // Not `isPending` of the session: it is true again during every later check.
  if (data === undefined || !isFetched) {
    return (
      <BarePage>
        <LoadingState />
      </BarePage>
    );
  }

  return (
    <AuthLayout>
      {data.details === null ? (
        <ClosedInvitation texts={CLOSED_TEXTS[data.state]} />
      ) : (
        <>
          <InvitationSummary invitation={data.details} />
          <NextStep
            id={invitationId}
            invitation={data.details}
            account={account}
          />
        </>
      )}
    </AuthLayout>
  );
};
