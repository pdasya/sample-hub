import type { Location } from "react-router";

import { PATHS } from "@/shared/config";

/** Travels in the history entry, not in the address, so that no link can choose where it leads. */
export const returnState = ({ pathname, search, hash }: Location) => ({
  returnPath: `${pathname}${search}${hash}`,
});

/** `//example.com` would be another site, although it starts like a path. */
const isOwnPath = (path: unknown): path is string =>
  typeof path === "string" && /^\/(?!\/)/.test(path);

export const readReturnPath = (state: unknown): string => {
  const path =
    typeof state === "object" && state !== null && "returnPath" in state
      ? state.returnPath
      : undefined;

  return isOwnPath(path) ? path : PATHS.home;
};
