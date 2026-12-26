import { QueryCache, QueryClient } from "@tanstack/react-query";

import { ApiError, ApiErrorCode } from "./errors";
import { dropDataOfOtherAccounts, isSessionKey, sessionQuery } from "./session";

const MAX_RETRIES = 1;

/** Answers of a proxy while the API restarts, and of the API while something it needs is down. */
const PASSING_STATUSES = new Set([502, 503, 504]);

/** Repeats only what can pass by itself: a refusal stays a refusal. */
const canRetry = (failures: number, error: unknown): boolean =>
  failures < MAX_RETRIES &&
  error instanceof ApiError &&
  (error.code === ApiErrorCode.NetworkError ||
    PASSING_STATUSES.has(error.status));

export const createQueryClient = (): QueryClient => {
  const queryClient = new QueryClient({
    queryCache: new QueryCache({
      // Asks again who is signed in, which leads to the sign-in screen or covers a screen with
      // unsaved input. A refused change does not do this, so that its message can be read.
      onError: (error, { queryKey }) => {
        if (
          error instanceof ApiError &&
          error.code === ApiErrorCode.NotSignedIn &&
          !isSessionKey(queryKey)
        ) {
          void queryClient.invalidateQueries({
            queryKey: sessionQuery.queryKey,
          });
        }
      },
    }),
    defaultOptions: {
      queries: {
        retry: canRetry,
        // The default waits for the connection in silence. This reports that it is lost.
        networkMode: "always",
        refetchOnReconnect: true,
      },
      mutations: {
        // The first attempt may have arrived although its answer did not.
        retry: false,
        // The default holds a change back while offline and sends it later by itself.
        networkMode: "always",
      },
    },
  });
  dropDataOfOtherAccounts(queryClient);

  return queryClient;
};
