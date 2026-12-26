import { readReturnState, type ReturnState } from "@shared/lib/return-state";

const KEY = "sample-hub:external-sign-in";

/**
 * The history entry of this tab does not come back from another site, so the way back waits here.
 * Only this tab sees it.
 */
export const keepReturnState = (returning: ReturnState) => {
  sessionStorage.setItem(KEY, JSON.stringify(returning));
};

/** Home if nothing was kept. */
export const takeReturnState = (): ReturnState => {
  const kept = sessionStorage.getItem(KEY);
  sessionStorage.removeItem(KEY);

  return readReturnState(kept === null ? undefined : JSON.parse(kept));
};
