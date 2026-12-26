import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { PageHeading } from "@shared/ui/layout";

import { INVITATION_STRINGS } from "../config/strings";

const Name = ({ children }: { children: string }) => (
  <b className="font-semibold break-words text-foreground">{children}</b>
);

/** Anyone can choose their name and the one of a space, so the address stands next to them. */
export const InvitationSummary = ({
  invitation,
}: {
  invitation: Schema<"InvitationDetails">;
}) => (
  <>
    <PageHeading title={INVITATION_STRINGS.title} />
    <section className="flex flex-col gap-2 rounded-xl border bg-card p-4 break-words text-(--color-zinc-600)">
      <div>
        <p className="m-0 font-semibold text-foreground">
          {INVITATION_STRINGS.invitedYou(invitation.invited_by_name)}
        </p>
        <p className="m-0 text-[13px]">{invitation.invited_by_email}</p>
      </div>
      <p className="m-0">
        {INVITATION_STRINGS.to} <Name>{invitation.workspace_name}</Name>{" "}
        {INVITATION_STRINGS.as}{" "}
        <Name>{SHARED_STRINGS.roles[invitation.role]}</Name>.{" "}
        {INVITATION_STRINGS.roleAccess[invitation.role]}
      </p>
      <p className="m-0 text-[13px]">
        {INVITATION_STRINGS.invitationFor} <Name>{invitation.email}</Name>,{" "}
        {INVITATION_STRINGS.worksUntil(new Date(invitation.expires_at))}
      </p>
    </section>
  </>
);
