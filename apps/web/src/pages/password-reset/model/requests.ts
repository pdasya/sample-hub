import { useMutation, useQueryClient } from "@tanstack/react-query";

import { apiRequest, type Schema, startSession } from "@shared/api";

/** Has a code sent. A new code is a new reset, with an id of its own. */
export const useSendCode = () =>
  useMutation({
    mutationFn: (email: string) =>
      apiRequest("post", "/api/password-resets", { body: { email } }),
  });

/** Saves the new password, which also signs in. */
export const useChangePassword = (resetId: string) => {
  const queryClient = useQueryClient();

  return useMutation({
    mutationFn: (body: Schema<"NewPassword">) =>
      apiRequest("post", "/api/password-resets/{reset_id}/password", {
        params: { path: { reset_id: resetId } },
        body,
      }),
    onSuccess: (account) => startSession(queryClient, account),
  });
};
