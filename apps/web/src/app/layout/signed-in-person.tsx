import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LogOutIcon } from "lucide-react";
import { useNavigate } from "react-router";

import { apiRequest, sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { Button } from "@shared/ui/button";

import { APP_STRINGS } from "../config/strings";

export const SignedInPerson = () => {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { data: account } = useQuery(sessionQuery);
  const signOut = useMutation({
    mutationFn: () => apiRequest("delete", "/api/session"),
    onSuccess: async () => {
      // The next person at this browser must not see what was loaded for this one.
      queryClient.clear();
      // Checked before leaving, so that the sign-in screen does not start with an empty page.
      await queryClient.prefetchQuery(sessionQuery);
      await navigate(PATHS.signIn);
    },
  });

  return (
    <div className="mt-auto flex flex-col gap-1 border-t pt-3">
      <span className="truncate px-2 font-medium" title={account?.email}>
        {account?.name}
      </span>
      <Button
        variant="ghost"
        className="h-11 justify-start px-2 has-[>svg]:px-2 lg:h-8.5"
        aria-disabled={signOut.isPending}
        onClick={() => {
          if (!signOut.isPending) {
            signOut.mutate();
          }
        }}
      >
        <LogOutIcon aria-hidden="true" />
        {signOut.isPending ? APP_STRINGS.signingOut : APP_STRINGS.signOut}
      </Button>
      {signOut.isError && (
        <p role="alert" className="m-0 px-2 text-xs text-destructive">
          {APP_STRINGS.signOutFailed}
        </p>
      )}
    </div>
  );
};
