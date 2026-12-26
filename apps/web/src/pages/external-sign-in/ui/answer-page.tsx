import { useQueryClient } from "@tanstack/react-query";
import { useEffect, useRef } from "react";
import { useNavigate, useParams, useSearchParams } from "react-router";

import {
  ExternalFailure,
  failureState,
  takeReturnState,
  toExternalFailure,
} from "@features/external-sign-in";
import { apiRequest, type Schema, startSession } from "@shared/api";
import { PATHS } from "@shared/config";
import { BarePage } from "@shared/ui/layout";
import { LoadingState } from "@shared/ui/screen-states";

import { pendingState } from "../model/pending-step";

/** What the other service answers if the person did not agree there. */
const CANCELLED = "access_denied";

/**
 * Another service sends the browser here. The page passes the answer on to the API and always leads
 * somewhere else, in place of this address, so that nobody comes back to an answer that was used.
 */
export const AnswerPage = () => {
  // The API refuses a name that it does not know.
  const provider = useParams().provider as Schema<"Provider">;
  const [query] = useSearchParams();
  const queryClient = useQueryClient();
  const navigate = useNavigate();
  const isSent = useRef(false);

  useEffect(() => {
    // The answer works once, and in development React runs an effect twice.
    if (isSent.current) {
      return;
    }
    isSent.current = true;
    const returning = takeReturnState();

    const fail = (failure: ExternalFailure) =>
      navigate(PATHS.signIn, {
        state: { ...returning, ...failureState(failure) },
        replace: true,
      });

    const passOn = async (code: string, state: string) => {
      const step = await apiRequest("post", "/api/external-sign-in/answer", {
        body: { provider, code, state },
      });

      if (step.step === "signed_in") {
        await startSession(queryClient, step.account);
        await navigate(returning.returnPath, { replace: true });
      } else {
        await navigate(PATHS.finishExternalSignIn, {
          state: { ...returning, ...pendingState(step, provider) },
          replace: true,
        });
      }
    };

    const code = query.get("code");

    if (code === null) {
      void fail(
        query.get("error") === CANCELLED
          ? ExternalFailure.Cancelled
          : ExternalFailure.Other,
      );
    } else {
      passOn(code, query.get("state") ?? "").catch((error: unknown) =>
        fail(toExternalFailure(error)),
      );
    }
  }, [provider, query, queryClient, navigate]);

  return (
    <BarePage>
      <LoadingState />
    </BarePage>
  );
};
