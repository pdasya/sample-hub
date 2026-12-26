import { useRef } from "react";
import { Link, useLocation } from "react-router";

import { PATHS } from "@shared/config";
import { returnState } from "@shared/lib/return-state";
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
export const SignedOutCover = ({ isOpen }: { isOpen: boolean }) => {
  const location = useLocation();
  const signIn = useRef<HTMLAnchorElement>(null);
  const focusedBefore = useRef<Element | null>(null);

  return (
    <AlertDialog open={isOpen}>
      <AlertDialogContent
        overlayClassName="bg-(--color-zinc-50)"
        onOpenAutoFocus={() => {
          focusedBefore.current = document.activeElement;
          // Radix focuses only its own button for cancelling, which this dialog does not have.
          signIn.current?.focus();
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();

          if (focusedBefore.current instanceof HTMLElement) {
            focusedBefore.current.focus();
          }
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>{STRINGS.title}</AlertDialogTitle>
          <AlertDialogDescription>{STRINGS.explanation}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <Button asChild variant="outline">
            <Link to={PATHS.signIn} state={returnState(location)} replace>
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
