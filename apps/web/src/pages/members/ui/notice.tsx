import { CircleCheckIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";

import { Alert, AlertTitle } from "@shared/ui/alert";

import { ChangeFailed } from "./change-failed";

interface Failure {
  error: Error;
  /** The person or address that the change was about. */
  about: string;
  opener: HTMLElement | null;
}

/**
 * What was done, or why it was not. It belongs to the page and takes the focus, because the row or
 * the button that did it is often gone by then.
 */
export const useNotice = (refresh: () => Promise<unknown>) => {
  // An object, so that the same text twice in a row takes the focus again.
  const [shown, setShown] = useState<{ text: string } | Failure>();
  const element = useRef<HTMLDivElement>(null);
  const title = useRef<HTMLHeadingElement>(null);

  useEffect(() => {
    if (shown !== undefined) {
      element.current?.focus();
    }
  }, [shown]);

  const returnTo = (opener: HTMLElement | null) => {
    (opener?.isConnected === true ? opener : title.current)?.focus();
  };

  const control = {
    show: (text: string) => {
      setShown({ text });
    },
    fail: (failure: Failure) => {
      setShown(failure);
    },
    clear: () => {
      setShown(undefined);
    },
    /** For a dialog that closes: to the notice if there is one, otherwise back to where it was. */
    focusOr: (opener: HTMLElement | null) => {
      if (element.current === null) {
        returnTo(opener);
      } else {
        element.current.focus();
      }
    },
  };

  const renderShown = () => {
    if (shown === undefined) {
      return null;
    }

    return "text" in shown ? (
      <Alert ref={element} role="status" tabIndex={-1} className="outline-none">
        <CircleCheckIcon aria-hidden="true" />
        <AlertTitle className="wrap-anywhere">{shown.text}</AlertTitle>
      </Alert>
    ) : (
      <div
        ref={element}
        role="group"
        aria-label={shown.about}
        tabIndex={-1}
        className="flex flex-col gap-1.5 outline-none"
      >
        <p className="m-0 font-medium wrap-anywhere">
          <bdi>{shown.about}</bdi>
        </p>
        <ChangeFailed
          error={shown.error}
          onReload={() => {
            setShown(undefined);
            void refresh();
            returnTo(shown.opener);
          }}
        />
      </div>
    );
  };

  return { control, titleRef: title, notice: renderShown() };
};

export type NoticeControl = ReturnType<typeof useNotice>["control"];
