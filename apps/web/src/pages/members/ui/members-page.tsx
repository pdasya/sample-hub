import { useQuery } from "@tanstack/react-query";
import { UserIcon } from "lucide-react";
import { useParams } from "react-router";

import type { Schema } from "@shared/api";
import { PageHeading } from "@shared/ui/layout";
import {
  EmptyState,
  LoadFailedState,
  LoadingState,
} from "@shared/ui/screen-states";

import { MEMBERS_STRINGS } from "../config/strings";
import {
  invitationsQuery,
  membersQuery,
  useRefresh,
  useWorkspace,
} from "../model/queries";
import { InvitationsPanel } from "./invitations-panel";
import { InviteDialog } from "./invite-dialog";
import { MembersPanel } from "./members-panel";
import { useNotice } from "./notice";
import { RolesPanel } from "./roles-panel";

const UNSENT_CHECK_MS = 10_000;

const isWaiting = ({ email_sent_at, has_expired }: Schema<"OpenInvitation">) =>
  email_sent_at === null && !has_expired;

const SharedSpace = ({
  workspace: { id, can_manage: canManage },
}: {
  workspace: Schema<"WorkspaceSummary">;
}) => {
  const members = useQuery(membersQuery(id));
  const invitations = useQuery({
    ...invitationsQuery(id),
    // The email is sent a moment after the invitation was saved.
    refetchInterval: ({ state }) =>
      state.data?.some(isWaiting) === true && UNSENT_CHECK_MS,
  });
  const { control, titleRef, notice } = useNotice(useRefresh(id));
  const isLoaded = members.data !== undefined && invitations.data !== undefined;
  const error = members.error ?? invitations.error;

  const content = () => {
    if (isLoaded) {
      return (
        <div className="grid items-start gap-4 xl:grid-cols-[minmax(0,1fr)_20rem]">
          <div className="flex min-w-0 flex-col gap-4">
            <MembersPanel
              workspaceId={id}
              members={members.data}
              canManage={canManage}
              notice={control}
            />
            <InvitationsPanel
              workspaceId={id}
              invitations={invitations.data}
              canManage={canManage}
              notice={control}
            />
          </div>
          <RolesPanel />
        </div>
      );
    }

    return error === null ? (
      <LoadingState />
    ) : (
      <LoadFailedState
        error={error}
        onRetry={() => {
          void members.refetch();
          void invitations.refetch();
        }}
      />
    );
  };

  return (
    <>
      <PageHeading
        titleRef={titleRef}
        title={MEMBERS_STRINGS.title}
        subtitle={MEMBERS_STRINGS.subtitle}
        actions={
          isLoaded && (
            <InviteDialog
              workspaceId={id}
              canManage={canManage}
              notice={control}
            />
          )
        }
      />
      {notice}
      {content()}
    </>
  );
};

export const MembersPage = () => {
  const { workspaceId = "" } = useParams();
  const workspace = useWorkspace(workspaceId);

  if (workspace === undefined) {
    return <LoadingState />;
  }

  return (
    <div className="flex flex-col gap-4">
      {workspace.is_personal ? (
        <>
          <PageHeading title={MEMBERS_STRINGS.title} />
          <EmptyState icon={UserIcon} {...MEMBERS_STRINGS.personal} />
        </>
      ) : (
        <SharedSpace workspace={workspace} />
      )}
    </div>
  );
};
