import { useRef } from "react";

import {
  AlertDialog,
  AlertDialogAction,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@shared/ui/alert-dialog";

import { APP_STRINGS } from "../config/strings";

/** Asks before something is done that loses what was typed. */
export const LeaveQuestion = ({
  texts,
  isOpen,
  onStay,
  onLeave,
}: {
  texts: { title: string; explanation: string; confirm: string };
  isOpen: boolean;
  onStay: () => void;
  onLeave: () => void;
}) => {
  const focusedBefore = useRef<Element | null>(null);
  const isLeaving = useRef(false);

  return (
    <AlertDialog
      open={isOpen}
      onOpenChange={(open) => {
        if (!open && !isLeaving.current) {
          onStay();
        }
      }}
    >
      <AlertDialogContent
        onOpenAutoFocus={() => {
          focusedBefore.current = document.activeElement;
          isLeaving.current = false;
        }}
        onCloseAutoFocus={(event) => {
          event.preventDefault();

          const target =
            !isLeaving.current && focusedBefore.current?.isConnected
              ? focusedBefore.current
              : document.querySelector("main");

          if (target instanceof HTMLElement) {
            target.focus({ preventScroll: true });
          }
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>{texts.title}</AlertDialogTitle>
          <AlertDialogDescription>{texts.explanation}</AlertDialogDescription>
        </AlertDialogHeader>
        <AlertDialogFooter>
          <AlertDialogCancel>{APP_STRINGS.unsaved.stay}</AlertDialogCancel>
          <AlertDialogAction
            onClick={() => {
              isLeaving.current = true;
              onLeave();
            }}
          >
            {texts.confirm}
          </AlertDialogAction>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
