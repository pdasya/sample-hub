import { UserPlusIcon } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@shared/ui/button";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
  DialogTrigger,
} from "@shared/ui/dialog";

import { MEMBERS_STRINGS } from "../config/strings";
import { useInvite } from "../model/changes";
import { InviteForm } from "./invite-form";
import type { NoticeControl } from "./notice";

const STRINGS = MEMBERS_STRINGS.invite;

export const InviteDialog = ({
  workspaceId,
  canManage,
  notice,
}: {
  workspaceId: string;
  /** An open form stays without this right, with the message that says so. */
  canManage: boolean;
  notice: NoticeControl;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const invite = useInvite(workspaceId);
  const trigger = useRef<HTMLButtonElement>(null);

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        // A failure of a closed form would be shown nowhere.
        if (invite.isPending) {
          return;
        }
        setIsOpen(open);
        invite.reset();

        if (open) {
          notice.clear();
        }
      }}
    >
      {canManage && (
        <DialogTrigger asChild>
          <Button ref={trigger}>
            <UserPlusIcon aria-hidden="true" />
            {STRINGS.open}
          </Button>
        </DialogTrigger>
      )}
      <DialogContent
        closeLabel={STRINGS.close}
        onCloseAutoFocus={(event) => {
          event.preventDefault();
          notice.focusOr(trigger.current);
        }}
      >
        <DialogHeader>
          <DialogTitle>{STRINGS.title}</DialogTitle>
          <DialogDescription>{STRINGS.explanation}</DialogDescription>
        </DialogHeader>
        <InviteForm
          invite={invite}
          onInvited={(email) => {
            setIsOpen(false);
            notice.show(MEMBERS_STRINGS.done.invited(email));
          }}
        />
      </DialogContent>
    </Dialog>
  );
};
