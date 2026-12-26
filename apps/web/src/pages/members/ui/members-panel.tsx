import { useQuery } from "@tanstack/react-query";
import { useRef, useState } from "react";

import { type Schema, sessionQuery } from "@shared/api";
import { Panel } from "@shared/ui/layout";

import { MEMBERS_STRINGS } from "../config/strings";
import type { MemberChange } from "../model/changes";
import { ConfirmMemberChange } from "./confirm-member-change";
import { MemberRow } from "./member-row";
import type { NoticeControl } from "./notice";

export const MembersPanel = ({
  workspaceId,
  members,
  canManage,
  notice,
}: {
  workspaceId: string;
  members: Schema<"WorkspaceMemberSummary">[];
  canManage: boolean;
  notice: NoticeControl;
}) => {
  const { data: account } = useQuery(sessionQuery);
  // Kept after an answer, so that the dialog does not go empty while it closes.
  const [question, setQuestion] = useState<MemberChange>();
  const [isAsking, setIsAsking] = useState(false);
  const opener = useRef<HTMLElement | null>(null);

  return (
    <Panel title={`${MEMBERS_STRINGS.members} (${String(members.length)})`}>
      <ul className="m-0 mt-2 list-none p-0">
        {members.map((member) => (
          <MemberRow
            key={member.account_id}
            workspaceId={workspaceId}
            member={member}
            isSelf={member.account_id === account?.id}
            canManage={canManage}
            onStart={notice.clear}
            onAsk={(change, openedFrom) => {
              notice.clear();
              opener.current = openedFrom;
              setQuestion(change);
              setIsAsking(true);
            }}
          />
        ))}
      </ul>
      {question !== undefined && (
        <ConfirmMemberChange
          workspaceId={workspaceId}
          question={question}
          isOpen={isAsking}
          onClose={() => {
            setIsAsking(false);
          }}
          onDone={(text) => {
            setIsAsking(false);
            notice.show(text);
          }}
          restoreFocus={() => {
            notice.focusOr(opener.current);
          }}
        />
      )}
    </Panel>
  );
};
