import { useMutation } from "@tanstack/react-query";
import { useEffect } from "react";

import { apiRequest, type Schema } from "@shared/api";
import { leaveTo } from "@shared/lib/leave-to";
import type { ReturnState } from "@shared/lib/return-state";
import { Button } from "@shared/ui/button";

import { EXTERNAL_SIGN_IN_STRINGS, PROVIDER_NAMES } from "../config/strings";
import { toExternalFailure } from "../model/external-failure";
import { keepReturnState } from "../model/kept-return-state";
import { useProviders } from "../model/providers";
import { ExternalFailureAlert } from "./external-failure-alert";
import { ProviderLogo } from "./provider-logo";

/** One button for each service that is connected, above the form. Nothing if there is none. */
export const ProviderButtons = ({ returning }: { returning: ReturnState }) => {
  const { providers } = useProviders();
  const start = useMutation({
    mutationFn: (provider: Schema<"Provider">) =>
      apiRequest("post", "/api/external-sign-in", { body: { provider } }),
  });
  const { reset } = start;
  // Also while the browser is still loading the other page.
  const isLeaving = start.isPending || start.isSuccess;

  // Going back can bring this page out of the memory of the browser, just as it was left.
  useEffect(() => {
    const wakeUp = ({ persisted }: PageTransitionEvent) => {
      if (persisted) {
        reset();
      }
    };
    globalThis.addEventListener("pageshow", wakeUp);

    return () => {
      globalThis.removeEventListener("pageshow", wakeUp);
    };
  }, [reset]);

  if (providers.length === 0) {
    return null;
  }

  return (
    <div className="flex flex-col gap-3">
      {start.isError && (
        <ExternalFailureAlert failure={toExternalFailure(start.error)} />
      )}
      {providers.map((provider) => (
        <Button
          key={provider}
          type="button"
          size="lg"
          variant="outline"
          aria-disabled={isLeaving}
          className="aria-disabled:opacity-50"
          onClick={() => {
            if (!isLeaving) {
              start.mutate(provider, {
                // Not in `useMutation`: there it would also run after the person has left this page.
                onSuccess: ({ authorization_url: url }) => {
                  keepReturnState(returning);
                  leaveTo(url);
                },
              });
            }
          }}
        >
          <ProviderLogo provider={provider} />
          {isLeaving && start.variables === provider
            ? EXTERNAL_SIGN_IN_STRINGS.opening(PROVIDER_NAMES[provider])
            : EXTERNAL_SIGN_IN_STRINGS.continueWith(PROVIDER_NAMES[provider])}
        </Button>
      ))}
      <div className="flex items-center gap-2.5 pt-2 text-xs text-(--color-zinc-600)">
        <span aria-hidden="true" className="flex-1 border-t" />
        {EXTERNAL_SIGN_IN_STRINGS.orWithEmail}
        <span aria-hidden="true" className="flex-1 border-t" />
      </div>
    </div>
  );
};
