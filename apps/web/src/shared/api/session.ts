import type { QueryClient } from "@tanstack/react-query";

import { apiQuery } from "./client";
import { ApiError, ApiErrorCode } from "./errors";
import type { components } from "./schema";

const SESSION_PATH = "/api/session";

/** Who is signed in. Fails with `not_signed_in` if nobody is. */
export const sessionQuery = apiQuery(SESSION_PATH);

export const isSessionKey = (queryKey: readonly unknown[]) =>
  queryKey[0] === SESSION_PATH;

/**
 * Drops everything that was loaded for one person as soon as they are signed out or somebody else is
 * signed in, also when that happened in another tab.
 */
export const dropDataOfOtherAccounts = (queryClient: QueryClient) => {
  let accountId: string | undefined;

  const dropLoadedData = () => {
    // Without an earlier account there is nothing to protect, and a page that is open without
    // signing in may be loading.
    if (accountId !== undefined) {
      queryClient.removeQueries({
        predicate: ({ queryKey }) => !isSessionKey(queryKey),
      });
    }
  };

  queryClient.getQueryCache().subscribe((event) => {
    if (event.type !== "updated" || !isSessionKey(event.query.queryKey)) {
      return;
    }
    const { action, query } = event;

    if (action.type === "success") {
      const account = queryClient.getQueryData(sessionQuery.queryKey);

      if (account?.id !== accountId) {
        dropLoadedData();
        accountId = account?.id;
      }
    }

    if (
      action.type === "error" &&
      action.error instanceof ApiError &&
      action.error.code === ApiErrorCode.NotSignedIn
    ) {
      dropLoadedData();
      accountId = undefined;
      // Otherwise a later check that fails without an answer would open the screens again.
      query.setState({ data: undefined });
    }
  });
};

export const startSession = async (
  queryClient: QueryClient,
  account: components["schemas"]["CurrentAccount"],
) => {
  // A check that is still under way would report the state before signing in.
  await queryClient.cancelQueries({ queryKey: sessionQuery.queryKey });
  queryClient.setQueryData(sessionQuery.queryKey, account);
};
