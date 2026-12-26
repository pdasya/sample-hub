import { CircleCheckIcon } from "lucide-react";
import { useCallback, useEffect, useMemo, useRef, useState } from "react";

import { Alert, AlertTitle } from "@shared/ui/alert";

/**
 * What was done. It takes the focus, because the button that did it is often gone by then, and
 * screen readers read it out for the same reason.
 */
export const useNotice = () => {
  const [shown, setShown] = useState<{ text: string }>();
  const element = useRef<HTMLDivElement>(null);

  // An object, so that the same text twice in a row takes the focus again.
  useEffect(() => {
    if (shown !== undefined) {
      element.current?.focus();
    }
  }, [shown]);

  const show = useCallback((text: string) => {
    setShown({ text });
  }, []);
  const clear = useCallback(() => {
    setShown(undefined);
  }, []);
  /** For a dialog that closes: to the notice if there is one, otherwise back to where it was. */
  const focusOr = useCallback((opener: HTMLElement | null) => {
    (element.current ?? opener)?.focus();
  }, []);

  return {
    control: useMemo(() => ({ show, clear, focusOr }), [show, clear, focusOr]),
    notice: shown !== undefined && (
      <Alert ref={element} tabIndex={-1} className="outline-none">
        <CircleCheckIcon aria-hidden="true" />
        <AlertTitle className="wrap-anywhere">{shown.text}</AlertTitle>
      </Alert>
    ),
  };
};

export type NoticeControl = ReturnType<typeof useNotice>["control"];
