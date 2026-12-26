import type { Location } from "react-router";

import { PATHS } from "../config";

/**
 * Where a person goes after signing in, and the address to fill in for them. Travels in the history
 * entry, not in the address, so that no link can choose where it leads. The pages for signing in,
 * signing up and a new password pass it on to each other.
 */
export interface ReturnState {
  returnPath: string;
  email: string;
}

export const returnState = (
  { pathname, search, hash }: Location,
  email = "",
): ReturnState => ({ returnPath: `${pathname}${search}${hash}`, email });

/** `//example.com` would be another site, although it starts like a path. */
const isOwnPath = (path: unknown): path is string =>
  typeof path === "string" && /^\/(?!\/)/.test(path);

/** Home and no address if the person came here by themselves. */
export const readReturnState = (state: unknown): ReturnState => {
  const { returnPath, email } = (state ?? {}) as Partial<
    Record<keyof ReturnState, unknown>
  >;

  return {
    returnPath: isOwnPath(returnPath) ? returnPath : PATHS.home,
    email: typeof email === "string" ? email : "",
  };
};
