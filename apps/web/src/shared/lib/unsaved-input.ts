import { useEffect, useSyncExternalStore } from "react";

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

/** For signing out here, which gives up what was typed. */
export const giveUpUnsavedInput = () => {
  forms.clear();
  notify();
};

/**
 * A form says here whether it holds something that a person would have to type again. While it does,
 * the end of the session leaves the screen open, covered until the same person has signed in again.
 * Not for a form with a password: nobody may find it there later.
 */
export const useUnsavedInput = (isUnsaved: boolean) => {
  useEffect(() => {
    if (!isUnsaved) {
      return;
    }
    const form = Symbol("form");
    forms.add(form);
    notify();

    return () => {
      forms.delete(form);
      notify();
    };
  }, [isUnsaved]);
};

export const useHasUnsavedInput = () =>
  useSyncExternalStore(subscribeToUnsavedInput, hasUnsavedInput);
