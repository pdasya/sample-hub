import { useRef } from "react";
import { useNavigate } from "react-router";

import { workspacePaths } from "@shared/config";
import {
  Dialog,
  DialogContent,
  DialogDescription,
  DialogHeader,
  DialogTitle,
} from "@shared/ui/dialog";

import { APP_STRINGS } from "../config/strings";
import { NewWorkspaceForm } from "./new-workspace-form";

const STRINGS = APP_STRINGS.newSpace;

/** Creates a workspace and opens it. `focusTrigger` is for closing without creating one. */
export const NewWorkspaceDialog = ({
  isOpen,
  onOpenChange,
  focusPage,
  focusTrigger,
}: {
  isOpen: boolean;
  onOpenChange: (isOpen: boolean) => void;
  focusPage: () => void;
  focusTrigger: () => void;
}) => {
  const navigate = useNavigate();
  const isCreated = useRef(false);

  return (
    <Dialog open={isOpen} onOpenChange={onOpenChange}>
      <DialogContent
        closeLabel={STRINGS.close}
        onCloseAutoFocus={(event) => {
          event.preventDefault();

          if (isCreated.current) {
            focusPage();
          } else {
            focusTrigger();
          }
          isCreated.current = false;
        }}
      >
        <DialogHeader>
          <DialogTitle>{STRINGS.title}</DialogTitle>
          <DialogDescription>{STRINGS.explanation}</DialogDescription>
        </DialogHeader>
        <NewWorkspaceForm
          onCreated={(workspace) => {
            isCreated.current = true;
            onOpenChange(false);
            void navigate(workspacePaths(workspace.id).home);
          }}
        />
      </DialogContent>
    </Dialog>
  );
};
