import { useQuery } from "@tanstack/react-query";

import { apiQuery } from "@shared/api";

/**
 * The services to offer. A page waits for `isReady`, so that the buttons do not push a form that is
 * already being filled in. Without an answer there are none, and the form works as usual.
 */
export const useProviders = () => {
  const { data, isFetched } = useQuery({
    ...apiQuery("/api/external-sign-in/providers"),
    staleTime: Infinity,
  });

  return { providers: data?.providers ?? [], isReady: isFetched };
};
