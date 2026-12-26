import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiRequest, startSession } from "@shared/api";
import { codeProblem } from "@shared/lib/code-problem";

/** Confirming the code, which also signs in, and sending a new one. */
export const useCodeRequests = (
  signUpId: string,
  {
    onRefusedCode,
    onNewCode,
  }: { onRefusedCode: () => void; onNewCode: () => void },
) => {
  const queryClient = useQueryClient();
  const params = { path: { sign_up_id: signUpId } };

  const confirm = useMutation({
    mutationFn: (code: string) =>
      apiRequest("post", "/api/sign-ups/{sign_up_id}/confirmation", {
        params,
        body: { code },
      }),
    onSuccess: (account) => startSession(queryClient, account),
    onError: (error) => {
      if (codeProblem(error) !== undefined) {
        onRefusedCode();
      }
    },
  });

  const renew = useMutation({
    mutationFn: () =>
      apiRequest("post", "/api/sign-ups/{sign_up_id}/code", { params }),
    onSuccess: onNewCode,
  });

  return {
    confirm,
    renew,
    isBusy: confirm.isPending || renew.isPending,
    clearRequests: () => {
      confirm.reset();
      renew.reset();
    },
  };
};
