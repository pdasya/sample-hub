import { useQuery } from "@tanstack/react-query";
import { CheckIcon, ChevronsUpDownIcon, PlusIcon } from "lucide-react";
import { type ComponentProps, useId, useRef, useState } from "react";
import { Link, useLocation } from "react-router";

import type { Schema } from "@shared/api";
import { SHARED_STRINGS, workspacePaths } from "@shared/config";
import { Button } from "@shared/ui/button";
import {
  DropdownMenu,
  DropdownMenuContent,
  DropdownMenuItem,
  DropdownMenuSeparator,
  DropdownMenuTrigger,
} from "@shared/ui/dropdown-menu";

import { APP_STRINGS } from "../config/strings";
import { NewWorkspaceDialog } from "./new-workspace-dialog";
import {
  useOpenWorkspace,
  workspaceName,
  workspacesQuery,
} from "./open-workspace";

type Workspace = Schema<"WorkspaceSummary">;

const WorkspaceItem = ({
  workspace,
  isOpen,
  onSelect,
}: {
  workspace: Workspace;
  isOpen: boolean;
  onSelect: () => void;
}) => (
  <DropdownMenuItem asChild onSelect={onSelect}>
    <Link
      to={workspacePaths(workspace.id).home}
      aria-current={isOpen ? "true" : undefined}
    >
      <span className="flex min-w-0 flex-1 flex-col">
        <span className="font-medium wrap-anywhere">
          {workspaceName(workspace)}
        </span>{" "}
        <span className="text-xs text-(--color-zinc-600)">
          {workspace.is_personal
            ? APP_STRINGS.personalSpace.access
            : SHARED_STRINGS.roles[workspace.role]}
        </span>
      </span>
      {isOpen && <CheckIcon aria-hidden="true" />}
    </Link>
  </DropdownMenuItem>
);

/** A shared workspace can be called "Personal" too. */
const openWorkspaceText = (workspace: Workspace) =>
  workspace.is_personal
    ? `${workspaceName(workspace)} · ${APP_STRINGS.personalSpace.access}`
    : workspaceName(workspace);

/** The menu passes the other properties. */
const SwitcherButton = ({
  labelId,
  text,
  ...props
}: { labelId: string; text: string } & ComponentProps<typeof Button>) => {
  const textId = useId();

  return (
    <Button
      variant="outline"
      aria-labelledby={`${labelId} ${textId}`}
      title={text}
      className="w-full justify-between bg-(--color-zinc-50) px-2.5 text-[13px] has-[>svg]:px-2.5"
      {...props}
    >
      <span id={textId} className="truncate">
        {text}
      </span>
      <ChevronsUpDownIcon
        aria-hidden="true"
        className="text-(--color-zinc-600)"
      />
    </Button>
  );
};

/** Shows which workspace is open, opens another one and creates new ones. */
export const WorkspaceSwitcher = ({ focusPage }: { focusPage: () => void }) => {
  const labelId = useId();
  const { data: workspaces } = useQuery(workspacesQuery);
  const openWorkspace = useOpenWorkspace();
  const [isCreating, setIsCreating] = useState(false);
  // Closes the form on every navigation, such as the browser's Back.
  const { key } = useLocation();
  const [shownKey, setShownKey] = useState(key);

  if (key !== shownKey) {
    setShownKey(key);
    setIsCreating(false);
  }
  const trigger = useRef<HTMLButtonElement>(null);
  /** Where the focus goes when the menu closes. By default it returns to the button. */
  const focusAfterMenu = useRef<(() => void) | undefined>(undefined);

  if (workspaces === undefined) {
    return null;
  }

  return (
    <div className="flex min-w-0 flex-col gap-1 max-lg:flex-1">
      <span
        id={labelId}
        className="px-2 text-[11px] font-semibold tracking-wider text-(--color-zinc-600) uppercase max-lg:sr-only"
      >
        {APP_STRINGS.space}
      </span>
      <DropdownMenu>
        <DropdownMenuTrigger asChild>
          <SwitcherButton
            ref={trigger}
            labelId={labelId}
            text={
              openWorkspace === undefined
                ? APP_STRINGS.chooseSpace
                : openWorkspaceText(openWorkspace)
            }
          />
        </DropdownMenuTrigger>
        <DropdownMenuContent
          align="start"
          className="w-64 max-w-[calc(100vw-2rem)]"
          onCloseAutoFocus={(event) => {
            if (focusAfterMenu.current !== undefined) {
              event.preventDefault();
              focusAfterMenu.current();
              focusAfterMenu.current = undefined;
            }
          }}
        >
          {workspaces.map((workspace) => (
            <WorkspaceItem
              key={workspace.id}
              workspace={workspace}
              isOpen={workspace.id === openWorkspace?.id}
              onSelect={() => {
                focusAfterMenu.current = focusPage;
              }}
            />
          ))}
          <DropdownMenuSeparator />
          <DropdownMenuItem
            onSelect={() => {
              // The form takes the focus itself.
              focusAfterMenu.current = () => undefined;
              setIsCreating(true);
            }}
          >
            <PlusIcon aria-hidden="true" />
            {APP_STRINGS.newSpace.title}
          </DropdownMenuItem>
        </DropdownMenuContent>
      </DropdownMenu>
      <NewWorkspaceDialog
        isOpen={isCreating}
        onOpenChange={setIsCreating}
        focusPage={focusPage}
        focusTrigger={() => {
          trigger.current?.focus();

          // Hidden if the window became wide or narrow in the meantime.
          if (document.activeElement !== trigger.current) {
            focusPage();
          }
        }}
      />
    </div>
  );
};
