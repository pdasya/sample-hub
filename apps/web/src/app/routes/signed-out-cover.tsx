import { useEffect, useEffectEvent, useRef } from "react";
import { Link, useLocation } from "react-router";

import { PATHS } from "@shared/config";
import { returnState } from "@shared/lib/return-state";
import { giveUpUnsavedInput } from "@shared/lib/unsaved-input";
import {
  AlertDialog,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@shared/ui/alert-dialog";
import { Button } from "@shared/ui/button";

import { APP_STRINGS } from "../config/strings";

const STRINGS = APP_STRINGS.signedOut;

/**
 * Hides a screen with unsaved input after the session has ended. Signing in happens in a new tab,
 * because this one would lose the input, for example on the way to Google and back.
 */
export const SignedOutCover = ({
  isOpen,
  onReturn,
}: {
  isOpen: boolean;
  /** Checks the session when the person comes back to this window. */
  onReturn: () => void;
}) => {
  const location = useLocation();
  const signIn = useRef<HTMLAnchorElement>(null);
  const focusedBefore = useRef<Element | null>(null);

  const checkSession = useEffectEvent(onReturn);

  // Queries repeat themselves only when the tab was hidden. The person may have signed in in a window
  // next to this one.
  useEffect(() => {
    if (!isOpen) {
      return;
    }

    const check = () => {
      checkSession();
    };
    globalThis.addEventListener("focus", check);

    return () => {
      globalThis.removeEventListener("focus", check);
    };
  }, [isOpen]);

  return (
    <AlertDialog open={isOpen}>
      <AlertDialogContent
        // The styles hide everything else on the page, also from printing and copying.
        data-signed-out-cover=""
        overlayClassName="bg-(--color-zinc-50)"
        onOpenAutoFocus={() => {
          focusedBefore.current = document.activeElement;
          // Radix focuses only its own button for cancelling, which this dialog does not have.
          signIn.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();

          // Another person gets fresh screens, without the field that had the focus.
          const target = focusedBefore.current?.isConnected
            ? focusedBefore.current
            : document.querySelector("main");

          if (target instanceof HTMLElement) {
            target.focus();
          }
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>{STRINGS.title}</AlertDialogTitle>
          <AlertDialogDescription>{STRINGS.explanation}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <Button asChild variant="outline">
            <Link
              to={PATHS.signIn}
              state={returnState(location)}
              replace
              onClick={({ altKey, ctrlKey, metaKey, shiftKey }) => {
                // With such a key the link opens elsewhere, and this page stays.
                if (!altKey && !ctrlKey && !metaKey && !shiftKey) {
                  giveUpUnsavedInput();
                }
              }}
            >
              {STRINGS.discard}
            </Link>
          </Button>
          <Button asChild>
            <a
              ref={signIn}
              href={PATHS.signIn}
              target="_blank"
              rel="noreferrer"
            >
              {STRINGS.signIn}
            </a>
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
