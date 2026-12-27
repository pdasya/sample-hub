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

import { NEW_SERIES_STRINGS } from "../config/strings";

const STRINGS = NEW_SERIES_STRINGS.steps.replace;

/** Asks before another template replaces steps that a person has changed. */
export const ReplaceStepsQuestion = ({
  isOpen,
  onKeep,
  onReplace,
  restoreFocus,
}: {
  isOpen: boolean;
  onKeep: () => void;
  onReplace: () => void;
  restoreFocus: () => void;
}) => (
  <AlertDialog
    open={isOpen}
    onOpenChange={() => {
      onKeep();
    }}
  >
    <AlertDialogContent
      onCloseAutoFocus={(event) => {
        event.preventDefault();
        restoreFocus();
      }}
    >
      <AlertDialogHeader>
        <AlertDialogTitle>{STRINGS.title}</AlertDialogTitle>
        <AlertDialogDescription>{STRINGS.explanation}</AlertDialogDescription>
      </AlertDialogHeader>
      <AlertDialogFooter>
        <AlertDialogCancel>{STRINGS.cancel}</AlertDialogCancel>
        <AlertDialogAction onClick={onReplace}>
          {STRINGS.confirm}
        </AlertDialogAction>
      </AlertDialogFooter>
    </AlertDialogContent>
  </AlertDialog>
);
