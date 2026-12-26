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
import { InviteForm } from "./invite-form";
import type { NoticeControl } from "./notice";

const STRINGS = MEMBERS_STRINGS.invite;

export const InviteDialog = ({
  workspaceId,
  notice,
}: {
  workspaceId: string;
  notice: NoticeControl;
}) => {
  const [isOpen, setIsOpen] = useState(false);
  const trigger = useRef<HTMLButtonElement>(null);

  return (
    <Dialog
      open={isOpen}
      onOpenChange={(open) => {
        setIsOpen(open);

        if (open) {
          notice.clear();
        }
      }}
    >
      <DialogTrigger asChild>
        <Button ref={trigger}>
          <UserPlusIcon aria-hidden="true" />
          {STRINGS.open}
        </Button>
      </DialogTrigger>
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
          workspaceId={workspaceId}
          onInvited={(email) => {
            setIsOpen(false);
            notice.show(MEMBERS_STRINGS.done.invited(email));
          }}
        />
      </DialogContent>
    </Dialog>
  );
};
