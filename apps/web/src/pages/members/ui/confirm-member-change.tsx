import { SHARED_STRINGS } from "@shared/config";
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

import { MEMBERS_STRINGS } from "../config/strings";
import { type MemberChange, useMemberChange } from "../model/changes";
import { useRefresh } from "../model/queries";
import { ChangeFailed } from "./change-failed";

const { confirm, done } = MEMBERS_STRINGS;

const questionTexts = ({ isSelf, role }: MemberChange) => {
  if (role !== null) {
    return {
      ...confirm.ownRole,
      explanation: confirm.ownRole.explanation(SHARED_STRINGS.roles[role]),
    };
  }

  return isSelf ? confirm.leave : confirm.remove;
};

export const ConfirmMemberChange = ({
  workspaceId,
  question,
  isOpen,
  onClose,
  onDone,
  restoreFocus,
}: {
  workspaceId: string;
  question: MemberChange;
  isOpen: boolean;
  onClose: () => void;
  onDone: (notice: string) => void;
  restoreFocus: () => void;
}) => {
  const change = useMemberChange(workspaceId);
  const refresh = useRefresh(workspaceId);
  const texts = questionTexts(question);
  const { member, isSelf, role } = question;

  const close = () => {
    if (!change.isPending) {
      change.reset();
      onClose();
    }
  };

  const submit = () => {
    if (!change.isPending) {
      change.mutate(question, {
        onSuccess: () => {
          onDone(role === null ? done.removed : done.ownRole);
        },
      });
    }
  };

  return (
    <AlertDialog
      open={isOpen}
      onOpenChange={() => {
        close();
      }}
    >
      <AlertDialogContent
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          restoreFocus();
        }}
      >
        <AlertDialogHeader>
          <AlertDialogTitle>{texts.title}</AlertDialogTitle>
          {!isSelf && (
            <p className="m-0 wrap-anywhere">
              <bdi className="font-medium">{member.name}</bdi>, {member.email}
            </p>
          )}
          <AlertDialogDescription>{texts.explanation}</AlertDialogDescription>
        </AlertDialogHeader>
        <ChangeFailed
          error={change.error}
          onReload={() => {
            close();
            void refresh();
          }}
        />
        <AlertDialogFooter>
          <AlertDialogCancel
            aria-disabled={change.isPending}
            className="aria-disabled:opacity-50"
          >
            {MEMBERS_STRINGS.cancel}
          </AlertDialogCancel>
          <Button
            variant="destructive"
            aria-disabled={change.isPending}
            className="aria-disabled:opacity-50"
            onClick={submit}
          >
            {change.isPending ? texts.submitting : texts.submit}
          </Button>
        </AlertDialogFooter>
      </AlertDialogContent>
    </AlertDialog>
  );
};
