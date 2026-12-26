import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiRequest, type Schema, sessionQuery } from "@shared/api";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";

import { INVITATION_STRINGS } from "../config/strings";
import { failureTexts } from "../model/failure-texts";

const STRINGS = INVITATION_STRINGS.otherAccount;

export const OtherAccount = ({
  invitedEmail,
  account,
}: {
  invitedEmail: string;
  account: Schema<"CurrentAccount">;
}) => {
  const queryClient = useQueryClient();
  const signOut = useMutation({
    mutationFn: () => apiRequest("delete", "/api/session"),
    // Forgets the account also if the check afterwards gets no answer. Finding nobody signed in
    // drops everything else that was loaded for it.
    onSuccess: () =>
      queryClient.resetQueries({ queryKey: sessionQuery.queryKey }),
  });

  return (
    <>
      <FailureAlert
        variant="warning"
        texts={{
          title: STRINGS.title,
          explanation: STRINGS.explanation(invitedEmail, account.email),
        }}
      />
      {signOut.isError && <FailureAlert texts={failureTexts(signOut.error)} />}
      <Button
        size="lg"
        aria-disabled={signOut.isPending}
        className="aria-disabled:opacity-50"
        onClick={() => {
          if (!signOut.isPending) {
            signOut.mutate();
          }
        }}
      >
        {signOut.isPending ? STRINGS.signingOut : STRINGS.signOut}
      </Button>
    </>
  );
};
