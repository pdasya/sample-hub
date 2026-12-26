import type { Ref } from "react";

import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { PageHeading } from "@shared/ui/layout";

import { INVITATION_STRINGS } from "../config/strings";

const Name = ({ children }: { children: string }) => (
  <bdi className="font-semibold break-words text-foreground">{children}</bdi>
);

/**
 * Anyone can choose their name and the one of a space. So the address stands next to them, and
 * `<bdi>` keeps characters that change the direction of writing from garbling the text around.
 */
export const InvitationSummary = ({
  titleRef,
  invitation,
}: {
  titleRef: Ref<HTMLHeadingElement>;
  invitation: Schema<"InvitationDetails">;
}) => (
  <>
    <PageHeading titleRef={titleRef} title={INVITATION_STRINGS.title} />
    <section className="flex flex-col gap-2 rounded-xl border bg-card p-4 break-words text-(--color-zinc-600)">
      <div>
        <p className="m-0 font-semibold text-foreground">
          <bdi>{invitation.invited_by_name}</bdi>{" "}
          {INVITATION_STRINGS.invitedYou}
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
