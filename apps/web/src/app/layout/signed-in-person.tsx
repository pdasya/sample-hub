import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { LoaderCircleIcon, LogOutIcon } from "lucide-react";
import { type ComponentProps, useState } from "react";
import { useNavigate } from "react-router";

import { apiRequest, sessionQuery } from "@shared/api";
import { PATHS } from "@shared/config";
import { giveUpUnsavedInput, hasUnsavedInput } from "@shared/lib/unsaved-input";
import { Button } from "@shared/ui/button";
import { Tooltip, TooltipContent, TooltipTrigger } from "@shared/ui/tooltip";

import { APP_STRINGS } from "../config/strings";
import { LeaveQuestion } from "./leave-question";

/**
 * The tooltip repeats the name of the button, which a screen reader would read out twice. Radix adds
 * the attribute even when the trigger or the button sets it to undefined.
 */
const UndescribedButton = (props: ComponentProps<typeof Button>) => (
  <Button {...props} aria-describedby={undefined} />
);

export const SignedInPerson = () => {
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const { data: account } = useQuery(sessionQuery);
  const [isAsking, setIsAsking] = useState(false);
  const signOut = useMutation({
    mutationFn: () => apiRequest("delete", "/api/session"),
    onSuccess: async () => {
      giveUpUnsavedInput();
      // The next person at this browser must not see what was loaded for this one.
      queryClient.clear();
      // Checked before leaving, so that the sign-in screen does not start with an empty page.
      await queryClient.prefetchQuery(sessionQuery);
      await navigate(PATHS.signIn);
    },
  });

  const buttonName = signOut.isPending
    ? APP_STRINGS.signingOut
    : APP_STRINGS.signOut;

  return (
    <div className="mt-auto flex flex-col gap-1 border-t pt-3">
      <div className="flex items-center gap-1">
        <span
          className="min-w-0 flex-1 truncate px-2 font-medium"
          title={account?.email}
        >
          {account?.name}
        </span>
        <Tooltip>
          <TooltipTrigger asChild>
            <UndescribedButton
              variant="ghost"
              size="icon"
              className="size-11 lg:size-8.5"
              aria-label={buttonName}
              aria-disabled={signOut.isPending}
              onClick={() => {
                if (signOut.isPending) {
                  return;
                }

                if (hasUnsavedInput()) {
                  setIsAsking(true);
                } else {
                  signOut.mutate();
                }
              }}
            >
              {signOut.isPending ? (
                <LoaderCircleIcon
                  aria-hidden="true"
                  className="animate-spin motion-reduce:animate-none"
                />
              ) : (
                <LogOutIcon aria-hidden="true" />
              )}
            </UndescribedButton>
          </TooltipTrigger>
          <TooltipContent>{buttonName}</TooltipContent>
        </Tooltip>
      </div>
      <LeaveQuestion
        texts={APP_STRINGS.unsaved.signOut}
        isOpen={isAsking}
        onStay={() => {
          setIsAsking(false);
        }}
        onLeave={() => {
          setIsAsking(false);
          signOut.mutate();
        }}
      />
      {signOut.isError && (
        <p role="alert" className="m-0 px-2 text-xs text-destructive">
          {APP_STRINGS.signOutFailed}
        </p>
      )}
    </div>
  );
};
