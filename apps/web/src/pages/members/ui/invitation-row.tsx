import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { Badge } from "@shared/ui/badge";
import { Button } from "@shared/ui/button";

import { MEMBERS_STRINGS } from "../config/strings";
import { useInvite, useWithdrawal } from "../model/changes";
import { useRefresh } from "../model/queries";
import { ChangeFailed } from "./change-failed";
import type { NoticeControl } from "./notice";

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
  const refresh = useRefresh(workspaceId);
  const isPending = invite.isPending || withdrawal.isPending;

  const start = (send: () => void) => {
    if (!isPending) {
      notice.clear();
      invite.reset();
      withdrawal.reset();
      send();
    }
  };

  return (
    <>
      <div className="flex flex-wrap items-center gap-2">
        <Button
          variant="outline"
          size="sm"
          aria-label={STRINGS.sendAgainTo(email)}
          aria-disabled={isPending}
          className="aria-disabled:opacity-50"
          onClick={() => {
            start(() => {
              invite.mutate(
                { email, role },
                {
                  onSuccess: () => {
                    notice.show(done.invited(email));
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
          aria-label={STRINGS.withdrawFrom(email)}
          aria-disabled={isPending}
          className="aria-disabled:opacity-50"
          onClick={() => {
            start(() => {
              withdrawal.mutate(id);
            });
          }}
        >
          {withdrawal.isPending ? STRINGS.withdrawing : STRINGS.withdraw}
        </Button>
      </div>
      <div className="basis-full empty:hidden">
        <ChangeFailed
          error={invite.error ?? withdrawal.error}
          onReload={() => {
            invite.reset();
            withdrawal.reset();
            void refresh();
          }}
        />
      </div>
    </>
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
      <p className="m-0 text-[13px] wrap-anywhere text-(--color-zinc-600)">
        {SHARED_STRINGS.roles[invitation.role]}, {STRINGS.invitedBy}{" "}
        <bdi>{invitation.invited_by_name}</bdi>
        {!invitation.has_expired &&
          `, ${STRINGS.worksUntil(new Date(invitation.expires_at))}`}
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
