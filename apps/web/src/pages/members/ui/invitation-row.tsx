import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { Badge } from "@shared/ui/badge";
import { Button } from "@shared/ui/button";

import { MEMBERS_STRINGS } from "../config/strings";
import { useInvite, useWithdrawal } from "../model/changes";
import type { NoticeControl } from "./notice";
import { RoleHint } from "./role-icon";

const { invitations: STRINGS, done } = MEMBERS_STRINGS;

type Invitation = Schema<"OpenInvitation">;

const InvitationState = ({ invitation }: { invitation: Invitation }) => {
  if (invitation.has_expired) {
    return <Badge variant="warning">{STRINGS.expired}</Badge>;
  }

  return invitation.email_sent_at === null ? (
    <Badge variant="neutral">{STRINGS.notSent}</Badge>
  ) : null;
};

const summary = ({
  role,
  invited_by_name: inviter,
  has_expired: hasExpired,
  expires_at: end,
}: Invitation) =>
  hasExpired
    ? STRINGS.summary(SHARED_STRINGS.roles[role], inviter)
    : STRINGS.summaryUntil(SHARED_STRINGS.roles[role], inviter, new Date(end));

const InvitationActions = ({
  workspaceId,
  invitation: { id, email, role },
  notice,
}: {
  workspaceId: string;
  invitation: Invitation;
  notice: NoticeControl;
}) => {
  const invite = useInvite(workspaceId);
  const withdrawal = useWithdrawal(workspaceId, () => {
    notice.show(done.withdrawn(email));
  });
  const isPending = invite.isPending || withdrawal.isPending;

  const fail = (error: Error, opener: HTMLElement) => {
    notice.fail({ error, about: email, opener });
  };

  const start = (send: () => void) => {
    if (!isPending) {
      notice.clear();
      send();
    }
  };

  return (
    <div className="flex flex-wrap items-center gap-2">
      <Button
        variant="outline"
        size="sm"
        aria-label={invite.isPending ? undefined : STRINGS.sendAgainTo(email)}
        aria-disabled={isPending}
        className="aria-disabled:opacity-50"
        onClick={({ currentTarget }) => {
          start(() => {
            invite.mutate(
              { email, role },
              {
                onSuccess: () => {
                  notice.show(done.invited(email));
                },
                onError: (error) => {
                  fail(error, currentTarget);
                },
              },
            );
          });
        }}
      >
        {invite.isPending ? STRINGS.sendingAgain : STRINGS.sendAgain}
      </Button>
      <Button
        variant="ghost"
        size="sm"
        aria-label={
          withdrawal.isPending ? undefined : STRINGS.withdrawFrom(email)
        }
        aria-disabled={isPending}
        className="aria-disabled:opacity-50"
        onClick={({ currentTarget }) => {
          start(() => {
            withdrawal.mutate(id, {
              onError: (error) => {
                fail(error, currentTarget);
              },
            });
          });
        }}
      >
        {withdrawal.isPending ? STRINGS.withdrawing : STRINGS.withdraw}
      </Button>
    </div>
  );
};

export const InvitationRow = ({
  workspaceId,
  invitation,
  canManage,
  notice,
}: {
  workspaceId: string;
  invitation: Invitation;
  canManage: boolean;
  notice: NoticeControl;
}) => (
  <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t py-3 first:border-t-0">
    <div className="min-w-0 flex-1 basis-56">
      <p className="m-0 flex flex-wrap items-center gap-2 font-medium wrap-anywhere">
        {invitation.email}
        <InvitationState invitation={invitation} />
      </p>
      <p className="m-0 flex gap-1.5 text-[13px] wrap-anywhere text-(--color-zinc-600)">
        <span className="mt-0.5 flex-none">
          <RoleHint role={invitation.role} />
        </span>
        {summary(invitation)}
      </p>
    </div>
    {canManage && (
      <InvitationActions
        workspaceId={workspaceId}
        invitation={invitation}
        notice={notice}
      />
    )}
  </li>
);
