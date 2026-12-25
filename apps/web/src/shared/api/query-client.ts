import { QueryClient } from "@tanstack/react-query";

import { ApiError } from "./errors";

const MAX_RETRIES = 1;

/** Answers of a proxy while the API restarts, and of the API while something it needs is down. */
const PASSING_STATUSES = new Set([502, 503, 504]);

/** Repeats only what can pass by itself: a refusal stays a refusal. */
const canRetry = (failures: number, error: unknown): boolean =>
  failures < MAX_RETRIES &&
  error instanceof ApiError &&
  (error.code === "network_error" || PASSING_STATUSES.has(error.status));

export const createQueryClient = (): QueryClient =>
  new QueryClient({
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
