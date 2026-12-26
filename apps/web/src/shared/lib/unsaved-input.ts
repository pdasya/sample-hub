import { useCallback, useEffect, useRef, useSyncExternalStore } from "react";

/** One entry for each open form with typed input. Holds no values: they stay in the form. */
const forms = new Set<symbol>();
const listeners = new Set<() => void>();

const notify = () => {
  for (const listener of listeners) {
    listener();
  }
};

export const hasUnsavedInput = () => forms.size > 0;

export const subscribeToUnsavedInput = (listener: () => void) => {
  listeners.add(listener);

  return () => {
    listeners.delete(listener);
  };
};

/** For signing out, or signing in as someone else, which gives up what was typed in every form. */
export const giveUpUnsavedInput = () => {
  forms.clear();
  notify();
};

/**
 * A form says here whether it holds something that a person would have to type again. While it does,
 * leaving the page is asked about first, and the end of the session leaves the screen open, covered
 * until the same person has signed in again. Not for a form with a password: nobody may find it
 * there later.
 *
 * Call the returned function once the input is saved, before opening another page.
 */
export const useUnsavedInput = (isUnsaved: boolean) => {
  const entry = useRef<symbol>(undefined);

  const remove = useCallback(() => {
    if (entry.current !== undefined) {
      forms.delete(entry.current);
      entry.current = undefined;
      notify();
    }
  }, []);

  useEffect(() => {
    if (!isUnsaved) {
      return;
    }
    entry.current = Symbol("form");
    forms.add(entry.current);
    notify();

    return remove;
  }, [isUnsaved, remove]);

  return remove;
};

export const useHasUnsavedInput = () =>
  useSyncExternalStore(subscribeToUnsavedInput, hasUnsavedInput);
