import type { Schema } from "@shared/api";
import {
  AlertDialog,
  AlertDialogCancel,
  AlertDialogContent,
  AlertDialogDescription,
  AlertDialogFooter,
  AlertDialogHeader,
  AlertDialogTitle,
} from "@shared/ui/alert-dialog";
import { Button } from "@shared/ui/button";
import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";

import { SERIES_STRINGS } from "../config/strings";
import { findLosses, type NarrowerAccess } from "../model/access-losses";
import { AccessOutdated } from "./access-outdated";

const STRINGS = SERIES_STRINGS.access;

const People = ({
  title,
  members,
}: {
  title: string;
  members: readonly Schema<"SeriesMemberSummary">[];
}) =>
  members.length > 0 && (
    <section>
      <h3 className="m-0 text-sm font-medium">{title}</h3>
      <ul className="m-0 mt-1 list-none p-0 text-sm">
        {members.map(({ account_id: id, name, email }) => (
          <li key={id} className="wrap-anywhere">
            <bdi>{name}</bdi>{" "}
            <span className="text-(--color-zinc-600)">{email}</span>
          </li>
        ))}
      </ul>
    </section>
  );

/** Opening a series less than before is asked first, with the names of those who lose something. */
export const NarrowAccessQuestion = ({
  groupAccess,
  members,
  isLoadingMembers,
  hasLoadFailed,
  isOpen,
  isPending,
  error,
  onSubmit,
  onReload,
  onLoadAgain,
  onClose,
  restoreFocus,
}: {
  groupAccess: NarrowerAccess;
  members: readonly Schema<"SeriesMemberSummary">[];
  /** Until then the names can be outdated, so nothing is saved. */
  isLoadingMembers: boolean;
  hasLoadFailed: boolean;
  isOpen: boolean;
  isPending: boolean;
  error: Error | null;
  onSubmit: () => void;
  onReload: () => void;
  onLoadAgain: () => void;
  onClose: () => void;
  restoreFocus: () => void;
}) => {
  const texts = STRINGS.narrow[groupAccess];
  const { loseAccess, onlyView } = findLosses(members, groupAccess);
  const isBlocked = isPending || isLoadingMembers || hasLoadFailed;

  return (
    <AlertDialog
      open={isOpen}
      onOpenChange={() => {
        if (!isPending) {
          onClose();
        }
      }}
    >
      <AlertDialogContent
        className="max-h-[calc(100dvh-2rem)] overflow-y-auto"
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          restoreFocus();
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>{texts.title}</AlertDialogTitle>
          <AlertDialogDescription>{texts.explanation}</AlertDialogDescription>
        </AlertDialogHeader>
        <div
          aria-busy={isLoadingMembers}
          className="flex flex-col gap-3 aria-busy:opacity-50"
        >
          <People
            title={STRINGS.loseAccess(loseAccess.length)}
            members={loseAccess}
          />
          <People
            title={STRINGS.onlyView(onlyView.length)}
            members={onlyView}
          />
          {loseAccess.length + onlyView.length === 0 && (
            <p className="m-0 text-sm">{STRINGS.nobodyLoses}</p>
          )}
        </div>
        {hasLoadFailed && <AccessOutdated onRetry={onLoadAgain} />}
        {error !== null && (
          <ChangeFailedAlert error={error} onReload={onReload} />
        )}
        <AlertDialogFooter>
          <AlertDialogCancel
            aria-disabled={isPending}
            className="aria-disabled:opacity-50"
          >
            {STRINGS.cancel}
          </AlertDialogCancel>
          <Button
            variant="destructive"
            aria-disabled={isBlocked}
            className="aria-disabled:opacity-50"
            onClick={() => {
              if (!isBlocked) {
                onSubmit();
              }
            }}
          >
            {isPending ? STRINGS.saving : texts.submit}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
