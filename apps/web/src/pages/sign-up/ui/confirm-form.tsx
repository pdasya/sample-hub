import { useQueryClient } from "@tanstack/react-query";

import { ApiError, ApiErrorCode, apiRequest, startSession } from "@shared/api";
import { EmailCodeForm } from "@shared/ui/email-code-form";

import { SIGN_UP_STRINGS } from "../config/strings";
import { failureTexts } from "../model/failure-texts";
import type { PendingSignUp } from "../model/pending-sign-up";

export const ConfirmForm = ({
  signUp: { id, email },
  onChangeEmail,
}: {
  signUp: PendingSignUp;
  onChangeEmail: () => void;
}) => {
  const queryClient = useQueryClient();
  const params = { path: { sign_up_id: id } };

  return (
    <EmailCodeForm
      email={email}
      explanation={SIGN_UP_STRINGS.confirm.explanation}
      onConfirm={async (code) => {
        const account = await apiRequest(
          "post",
          "/api/sign-ups/{sign_up_id}/confirmation",
          { params, body: { code } },
        );
        await startSession(queryClient, account);
      }}
      onRenew={() =>
        apiRequest("post", "/api/sign-ups/{sign_up_id}/code", { params })
      }
      failureTexts={failureTexts}
      closed={{
        isClosed: (error) =>
          error instanceof ApiError && error.code === ApiErrorCode.NotFound,
        texts: SIGN_UP_STRINGS.failed.signUpGone,
      }}
      onChangeEmail={onChangeEmail}
    />
  );
};
