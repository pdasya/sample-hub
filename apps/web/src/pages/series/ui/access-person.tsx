import { LockIcon } from "lucide-react";

import type { Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { Badge } from "@shared/ui/badge";
import { RoleIcon } from "@shared/ui/role-icon";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@shared/ui/select";

import { SERIES_STRINGS } from "../config/strings";
import type { GivenRole } from "../model/access-changes";

const STRINGS = SERIES_STRINGS.access;
const { roles } = SHARED_STRINGS;

const GIVEN_ROLES: readonly GivenRole[] = ["editor", "viewer"];

/** A select has no empty value. */
const NO_ROLE = "none";

const sourceOf = ({
  role,
  direct_role: directRole,
  group_role: groupRole,
}: Schema<"SeriesMemberSummary">) => {
  if (directRole === null) {
    return STRINGS.throughGroup;
  }

  if (groupRole === null) {
    return STRINGS.direct;
  }

  if (directRole === groupRole) {
    return STRINGS.both;
  }

  return role === directRole
    ? STRINGS.directAndGroup(roles[groupRole])
    : STRINGS.groupAndDirect(roles[directRole]);
};

const RoleSelect = ({
  name,
  role,
  isPending,
  isDisabled,
  onChange,
}: {
  name: string;
  /** The one given in the series. */
  role: GivenRole | null;
  isPending: boolean;
  isDisabled: boolean;
  onChange: (role: GivenRole | null) => void;
}) => (
  <Select
    value={role ?? NO_ROLE}
    disabled={isDisabled}
    onValueChange={(value) => {
      onChange(GIVEN_ROLES.find((given) => given === value) ?? null);
    }}
  >
    <SelectTrigger
      aria-label={STRINGS.roleOf(name)}
      aria-busy={isPending}
      className="w-36 aria-busy:opacity-50"
    >
      <SelectValue />
    </SelectTrigger>
    <SelectContent>
      <SelectItem value={NO_ROLE}>{STRINGS.noRole}</SelectItem>
      {GIVEN_ROLES.map((given) => (
        <SelectItem key={given} value={given}>
          {roles[given]}
        </SelectItem>
      ))}
    </SelectContent>
  </Select>
);

export const AccessPerson = ({
  member,
  isSelf,
  canManage,
  pendingRole,
  isDisabled,
  onChange,
}: {
  member: Schema<"SeriesMemberSummary">;
  isSelf: boolean;
  canManage: boolean;
  /** The role that is being saved, undefined if there is none. */
  pendingRole: GivenRole | null | undefined;
  /** While something else is being saved. */
  isDisabled: boolean;
  onChange: (role: GivenRole | null) => void;
}) => {
  const { name, email, role, direct_role: directRole } = member;

  return (
    <li className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 border-t py-3 first:border-t-0">
      <div className="min-w-0 flex-1 basis-56">
        <p className="m-0 flex flex-wrap items-center gap-2 font-medium wrap-anywhere">
          <bdi>{name}</bdi>
          {isSelf && <Badge variant="neutral">{STRINGS.you}</Badge>}
        </p>
        <p className="m-0 text-[13px] wrap-anywhere text-(--color-zinc-600)">
          {email}
        </p>
        <p className="m-0 mt-1 flex items-start gap-1.5 text-[13px] text-(--color-zinc-700)">
          {role === null ? (
            <>
              <LockIcon
                aria-hidden="true"
                className="mt-0.5 size-4 flex-none text-(--color-zinc-600)"
              />
              {STRINGS.noAccess}
            </>
          ) : (
            <>
              <RoleIcon role={role} className="mt-0.5" />
              <span>
                <span className="font-medium">{roles[role]}</span>
                {directRole !== "owner" && ` · ${sourceOf(member)}`}
              </span>
            </>
          )}
        </p>
      </div>
      {canManage && directRole !== "owner" && (
        <RoleSelect
          name={name}
          role={pendingRole === undefined ? directRole : pendingRole}
          isPending={pendingRole !== undefined}
          isDisabled={isDisabled}
          onChange={onChange}
        />
      )}
    </li>
  );
};
