import type { QueryClient } from "@tanstack/react-query";

import { apiQuery } from "./client";
import type { components } from "./schema";

const SESSION_PATH = "/api/session";

/** Who is signed in. Fails with `not_signed_in` if nobody is. */
export const sessionQuery = apiQuery(SESSION_PATH);

export const isSessionKey = (queryKey: readonly unknown[]) =>
  queryKey[0] === SESSION_PATH;

/**
 * Drops everything that was loaded for one person as soon as the session belongs to another one, also
 * when they signed in in another tab.
 */
export const dropDataOfOtherAccounts = (queryClient: QueryClient) => {
  let accountId: string | undefined;

  queryClient.getQueryCache().subscribe((event) => {
    if (
      event.type !== "updated" ||
      event.action.type !== "success" ||
      !isSessionKey(event.query.queryKey)
    ) {
      return;
    }
    const account = queryClient.getQueryData(sessionQuery.queryKey);

    if (account !== undefined && account.id !== accountId) {
      accountId = account.id;
      queryClient.removeQueries({
        predicate: ({ queryKey }) => !isSessionKey(queryKey),
      });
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
