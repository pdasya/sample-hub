import type { QueryClient } from "@tanstack/react-query";

import { apiQuery } from "./client";
import type { components } from "./schema";

const SESSION_PATH = "/api/session";

/** Who is signed in. Fails with `not_signed_in` if nobody is. */
export const sessionQuery = apiQuery(SESSION_PATH);

export const isSessionKey = (queryKey: readonly unknown[]) =>
  queryKey[0] === SESSION_PATH;

/** What was loaded before may belong to another person, so only the new session is kept. */
export const startSession = async (
  queryClient: QueryClient,
  account: components["schemas"]["CurrentAccount"],
) => {
  // A check that is still under way would report the state before signing in.
  await queryClient.cancelQueries({ queryKey: sessionQuery.queryKey });
  queryClient.removeQueries({
    predicate: ({ queryKey }) => !isSessionKey(queryKey),
  });
  queryClient.setQueryData(sessionQuery.queryKey, account);
};
