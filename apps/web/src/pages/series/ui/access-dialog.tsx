import { useQuery } from "@tanstack/react-query";
import { LockIcon, UsersIcon } from "lucide-react";
import { useRef, useState } from "react";

import { type Schema, sessionQuery } from "@shared/api";
import { Button } from "@shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@shared/ui/dialog";
import { LoadFailedState, LoadingState } from "@shared/ui/screen-states";

import { SERIES_STRINGS } from "../config/strings";
import {
  type AccessChange,
  useAccessChange,
  useRefreshAccess,
} from "../model/access-changes";
import type { NarrowerAccess } from "../model/access-losses";
import { seriesMembersQuery } from "../model/queries";
import { AccessFailure } from "./access-failure";
import { AccessOutdated } from "./access-outdated";
import { AccessPerson } from "./access-person";
import { ACCESS_LEVELS, GroupAccess } from "./group-access";
import { NarrowAccessQuestion } from "./narrow-access-question";

const STRINGS = SERIES_STRINGS.access;

interface Question {
  groupAccess: NarrowerAccess;
  /** The one that the person saw, so that a change made since then is not overwritten. */
  version: number;
}

type Change = ReturnType<typeof useAccessChange>;

const isNarrower = (
  next: Schema<"GroupAccess">,
  current: Schema<"GroupAccess">,
): next is NarrowerAccess =>
  ACCESS_LEVELS.indexOf(next) < ACCESS_LEVELS.indexOf(current);

const pendingRoleOf = (change: Change, accountId: string) =>
  change.isPending &&
  "member" in change.variables &&
  change.variables.member.account_id === accountId
    ? change.variables.role
    : undefined;

const pendingGroupAccess = ({ isPending, variables }: Change) =>
  isPending && "groupAccess" in variables ? variables.groupAccess : undefined;

const AccessSettings = ({
  workspaceId,
  series,
  members,
  isLoadingMembers,
  hasLoadFailed,
  change,
}: {
  workspaceId: string;
  series: Schema<"SeriesSummary">;
  members: Schema<"SeriesMemberSummary">[];
  isLoadingMembers: boolean;
  /** Then `members` are the ones from before. */
  hasLoadFailed: boolean;
  change: Change;
}) => {
  const { data: account } = useQuery(sessionQuery);
  const refresh = useRefreshAccess(workspaceId, series.id);
  // Kept after an answer, so that the question does not go empty while it closes.
  const [question, setQuestion] = useState<Question>();
  const [isAsking, setIsAsking] = useState(false);
  // The names that were confirmed. After the change nobody in the new list has anything to lose.
  const [confirmedMembers, setConfirmedMembers] =
    useState<Schema<"SeriesMemberSummary">[]>();
  const groupSelect = useRef<HTMLButtonElement>(null);
  const { can_manage: canManage, group_access: groupAccess } = series;
  const savedGroupAccess = pendingGroupAccess(change);

  const save = (next: AccessChange) => {
    if (!change.isPending) {
      change.mutate(next);
    }
  };

  const chooseGroupAccess = (next: Schema<"GroupAccess">) => {
    if (change.isPending) {
      return;
    }

    if (isNarrower(next, groupAccess)) {
      change.reset();
      setQuestion({ groupAccess: next, version: series.version });
      setConfirmedMembers(undefined);
      setIsAsking(true);
      // Someone may have joined the space, or got a role, since the dialog was opened.
      void refresh();
    } else {
      save({ groupAccess: next, version: series.version });
    }
  };

  const loadAgain = () => {
    change.reset();
    setIsAsking(false);
    void refresh();
  };

  return (
    <>
      {change.error !== null && !isAsking && (
        <AccessFailure
          about={
            "member" in change.variables
              ? change.variables.member.name
              : STRINGS.group
          }
          error={change.error}
          onReload={(focusedBefore) => {
            loadAgain();

            if (focusedBefore instanceof HTMLElement) {
              focusedBefore.focus();
            }
          }}
        />
      )}
      {hasLoadFailed && !isAsking && (
        <AccessOutdated
          onRetry={() => {
            void refresh();
          }}
        />
      )}
      {!members.some(({ direct_role: role }) => role === "owner") && (
        <p className="m-0 text-sm">
          {STRINGS.ownerAway(series.owner.name)}
          {groupAccess !== "none" && ` ${STRINGS.spaceOwnersEdit}`}
        </p>
      )}
      <GroupAccess
        ref={groupSelect}
        groupAccess={savedGroupAccess ?? groupAccess}
        canManage={canManage}
        isPending={savedGroupAccess !== undefined}
        isDisabled={change.isPending && savedGroupAccess === undefined}
        onChange={chooseGroupAccess}
      />
      <section>
        <h3 className="m-0 text-sm font-medium">
          {STRINGS.people(members.length)}
        </h3>
        {canManage && (
          <p className="m-0 text-[13px] text-(--color-zinc-600)">
            {STRINGS.twoRoles}
          </p>
        )}
        <ul className="m-0 mt-1 list-none p-0">
          {members.map((member) => (
            <AccessPerson
              key={member.account_id}
              member={member}
              isSelf={member.account_id === account?.id}
              canManage={canManage}
              pendingRole={pendingRoleOf(change, member.account_id)}
              isDisabled={
                change.isPending &&
                pendingRoleOf(change, member.account_id) === undefined
              }
              onChange={(role) => {
                save({ member, role });
              }}
            />
          ))}
        </ul>
      </section>
      {question !== undefined && (
        <NarrowAccessQuestion
          groupAccess={question.groupAccess}
          members={confirmedMembers ?? members}
          isLoadingMembers={isLoadingMembers}
          hasLoadFailed={hasLoadFailed}
          isOpen={isAsking}
          isPending={change.isPending}
          error={change.error}
          onSubmit={() => {
            setConfirmedMembers(members);
            change.mutate(question, {
              onSuccess: () => {
                setIsAsking(false);
              },
              onError: () => {
                setConfirmedMembers(undefined);
              },
            });
          }}
          onReload={loadAgain}
          onLoadAgain={() => {
            void refresh();
          }}
          onClose={() => {
            change.reset();
            setIsAsking(false);
          }}
          restoreFocus={() => {
            groupSelect.current?.focus();
          }}
        />
      )}
    </>
  );
};

/** Who can open the series and why. The owner of the series also changes it here. */
export const AccessDialog = ({
  workspaceId,
  series,
}: {
  workspaceId: string;
  series: Schema<"SeriesSummary">;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const change = useAccessChange(workspaceId, series.id);
  const members = useQuery({
    ...seriesMembersQuery(workspaceId, series.id),
    enabled: isOpen,
  });
  const Icon = series.group_access === "none" ? LockIcon : UsersIcon;

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        // A failure in a closed dialog would be shown nowhere.
        if (!change.isPending) {
          change.reset();
          setIsOpen(open);
        }
      }}
    >
      <DialogTrigger asChild>
        <Button variant="outline">
          <Icon aria-hidden="true" />
          {STRINGS.open}
        </Button>
      </DialogTrigger>
      <DialogContent closeLabel={STRINGS.close} className="sm:max-w-xl">
        <DialogHeader>
          <DialogTitle>{STRINGS.title}</DialogTitle>
          <DialogDescription>
            {series.can_manage
              ? STRINGS.manages
              : STRINGS.asksOwner(series.owner.name)}
          </DialogDescription>
        </DialogHeader>
        {members.data !== undefined && (
          <AccessSettings
            workspaceId={workspaceId}
            series={series}
            members={members.data}
            isLoadingMembers={members.isFetching}
            hasLoadFailed={members.isRefetchError}
            change={change}
          />
        )}
        {members.data === undefined &&
          (members.error === null ? (
            <LoadingState />
          ) : (
            <LoadFailedState
              error={members.error}
              onRetry={() => {
                void members.refetch();
              }}
            />
          ))}
      </DialogContent>
    </Dialog>
  );
};
