import { useQuery } from "@tanstack/react-query";
import { useEffect } from "react";
import { useBlocker } from "react-router";

import { sessionQuery } from "@shared/api";
import { hasUnsavedInput, useHasUnsavedInput } from "@shared/lib/unsaved-input";

import { APP_STRINGS } from "../config/strings";
import { LeaveQuestion } from "./leave-question";

const askBrowser = (event: BeforeUnloadEvent) => {
  event.preventDefault();
};

/**
 * Asks before a page with unsaved input is left: by a link, by Back, or by closing or reloading the
 * tab, where the browser asks in its own words.
 */
export const LeaveGuard = () => {
  const isUnsaved = useHasUnsavedInput();
  const { data: account } = useQuery(sessionQuery);
  // Not from the last render: a form that was just saved opens the next page at once.
  const blocker = useBlocker(
    ({ currentLocation, nextLocation }) =>
      hasUnsavedInput() && currentLocation.pathname !== nextLocation.pathname,
  );

  useEffect(() => {
    if (!isUnsaved) {
      return;
    }
    globalThis.addEventListener("beforeunload", askBrowser);

    return () => {
      globalThis.removeEventListener("beforeunload", askBrowser);
    };
  }, [isUnsaved]);

  return (
    <LeaveQuestion
      texts={APP_STRINGS.unsaved.leave}
      // The cover of an ended session hides the page and this question with it.
      isOpen={blocker.state === "blocked" && account !== undefined}
      onStay={() => {
        blocker.reset?.();
      }}
      onLeave={() => {
        blocker.proceed?.();
      }}
    />
  );
};
