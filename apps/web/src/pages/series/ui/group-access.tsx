import type { Ref } from "react";

import type { Schema } from "@shared/api";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@shared/ui/select";

import { SERIES_STRINGS } from "../config/strings";

const STRINGS = SERIES_STRINGS.access;

type GroupAccessLevel = Schema<"GroupAccess">;

/** From closed to open for everyone to change. */
export const ACCESS_LEVELS: readonly GroupAccessLevel[] = [
  "none",
  "view",
  "edit",
];

/** What the series allows to everyone in the space. */
export const GroupAccess = ({
  ref,
  groupAccess,
  canManage,
  isPending,
  isDisabled,
  onChange,
}: {
  ref: Ref<HTMLButtonElement>;
  groupAccess: GroupAccessLevel;
  canManage: boolean;
  isPending: boolean;
  /** While something else is being saved. */
  isDisabled: boolean;
  onChange: (groupAccess: GroupAccessLevel) => void;
}) => (
  <div className="flex flex-wrap items-center justify-between gap-x-4 gap-y-2 rounded-lg border bg-(--color-zinc-50) px-4 py-3">
    <div className="min-w-0 flex-1 basis-56">
      <h3 className="m-0 text-sm font-medium">{STRINGS.group}</h3>
      <p className="m-0 text-[13px] text-(--color-zinc-700)">
        {STRINGS.groupAccess[groupAccess].explanation}
      </p>
    </div>
    {canManage && (
      <Select
        value={groupAccess}
        disabled={isDisabled}
        onValueChange={(value) => {
          onChange(value as GroupAccessLevel);
        }}
      >
        <SelectTrigger
          ref={ref}
          aria-label={STRINGS.group}
          aria-busy={isPending}
          className="w-36 bg-background aria-busy:opacity-50"
        >
          <SelectValue />
        </SelectTrigger>
        <SelectContent>
          {ACCESS_LEVELS.map((level) => (
            <SelectItem key={level} value={level}>
              {STRINGS.groupAccess[level].name}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
    )}
  </div>
);
