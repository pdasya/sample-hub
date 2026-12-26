import { type Ref, useRef } from "react";

import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { Badge } from "@shared/ui/badge";
import { Button } from "@shared/ui/button";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@shared/ui/select";

import { ROLES } from "../config/roles";
import { MEMBERS_STRINGS } from "../config/strings";
import { type MemberChange, useMemberChange } from "../model/changes";
import { useRefresh } from "../model/queries";
import { ChangeFailed } from "./change-failed";

const RoleSelect = ({
  ref,
  name,
  role,
  isPending,
  onChange,
}: {
  ref: Ref<HTMLButtonElement>;
  name: string;
  role: Schema<"Role">;
  isPending: boolean;
  onChange: (role: Schema<"Role">) => void;
}) => (
  <Select
    value={role}
    onValueChange={(value) => {
      onChange(value as Schema<"Role">);
    }}
  >
    <SelectTrigger
      ref={ref}
      aria-label={MEMBERS_STRINGS.roleOf(name)}
      aria-busy={isPending}
      className="w-28"
    >
      <SelectValue />
    </SelectTrigger>
    <SelectContent>
      {ROLES.map((value) => (
        <SelectItem key={value} value={value}>
          {SHARED_STRINGS.roles[value]}
        </SelectItem>
      ))}
    </SelectContent>
  </Select>
);

export const MemberRow = ({
  workspaceId,
  member,
  isSelf,
  canManage,
  onStart,
  onAsk,
}: {
  workspaceId: string;
  member: Schema<"WorkspaceMemberSummary">;
  isSelf: boolean;
  canManage: boolean;
  onStart: () => void;
  /** For a change that needs a confirmation. The focus returns to `opener`. */
  onAsk: (change: MemberChange, opener: HTMLElement | null) => void;
}) => {
  const select = useRef<HTMLButtonElement>(null);
  const change = useMemberChange(workspaceId);
  const refresh = useRefresh(workspaceId);
  const shownRole = change.isPending
    ? (change.variables.role ?? member.role)
    : member.role;

  const chooseRole = (role: Schema<"Role">) => {
    if (change.isPending) {
      return;
    }
    change.reset();

    // Whoever gives up their own role cannot take it back.
    if (isSelf) {
      onAsk({ member, isSelf, role }, select.current);
    } else {
      onStart();
      change.mutate({ member, isSelf, role });
    }
  };

  return (
    <li className="flex flex-col gap-3 border-t py-3 first:border-t-0">
      <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2">
        <div className="min-w-0 flex-1 basis-56">
          <p className="m-0 flex flex-wrap items-center gap-2 font-medium wrap-anywhere">
            <bdi>{member.name}</bdi>
            {isSelf && <Badge variant="neutral">{MEMBERS_STRINGS.you}</Badge>}
          </p>
          <p className="m-0 text-[13px] wrap-anywhere text-(--color-zinc-600)">
            {member.email}
          </p>
        </div>
        {canManage ? (
          <div className="flex items-center gap-2">
            <RoleSelect
              ref={select}
              name={member.name}
              role={shownRole}
              isPending={change.isPending}
              onChange={chooseRole}
            />
            <Button
              variant="ghost"
              aria-label={
                isSelf
                  ? MEMBERS_STRINGS.leave
                  : MEMBERS_STRINGS.removeNamed(member.name)
              }
              className="w-28"
              onClick={(event) => {
                change.reset();
                onAsk({ member, isSelf, role: null }, event.currentTarget);
              }}
            >
              {isSelf ? MEMBERS_STRINGS.leave : MEMBERS_STRINGS.remove}
            </Button>
          </div>
        ) : (
          <span>{SHARED_STRINGS.roles[member.role]}</span>
        )}
      </div>
      <ChangeFailed
        error={change.error}
        onReload={() => {
          change.reset();
          void refresh();
          // The button of the message is gone.
          select.current?.focus();
        }}
      />
    </li>
  );
};
