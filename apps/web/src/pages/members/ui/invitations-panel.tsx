import type { Schema } from "@shared/api";
import { Panel } from "@shared/ui/layout";

import { MEMBERS_STRINGS } from "../config/strings";
import { InvitationRow } from "./invitation-row";
import type { NoticeControl } from "./notice";

const STRINGS = MEMBERS_STRINGS.invitations;

export const InvitationsPanel = ({
  workspaceId,
  invitations,
  canManage,
  notice,
}: {
  workspaceId: string;
  invitations: Schema<"OpenInvitation">[];
  canManage: boolean;
  notice: NoticeControl;
}) => (
  <Panel title={STRINGS.title}>
    {invitations.length === 0 ? (
      <p className="mt-2 mb-0 text-(--color-zinc-600)">{STRINGS.none}</p>
    ) : (
      <ul className="m-0 mt-2 list-none p-0">
        {invitations.map((invitation) => (
          <InvitationRow
            // Not the id: sending again gives a new one, and the row has to live until the answer.
            key={invitation.email.toLowerCase()}
            workspaceId={workspaceId}
            invitation={invitation}
            canManage={canManage}
            notice={notice}
          />
        ))}
      </ul>
    )}
  </Panel>
);
