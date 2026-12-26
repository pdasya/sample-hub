import { CrownIcon, EyeIcon, type LucideIcon, PencilIcon } from "lucide-react";
import type { ReactNode } from "react";

import type { Schema } from "@shared/api";
import { cn } from "@shared/lib/utils";
import { Tooltip, TooltipContent, TooltipTrigger } from "@shared/ui/tooltip";

import { MEMBERS_STRINGS } from "../config/strings";

type Role = Schema<"Role">;

const ICONS: Record<Role, LucideIcon> = {
  owner: CrownIcon,
  editor: PencilIcon,
  viewer: EyeIcon,
};

/** Decoration: the name of the role always stands next to it. */
export const RoleIcon = ({
  role,
  className,
}: {
  role: Role;
  className?: string;
}) => {
  const Icon = ICONS[role];

  return (
    <Icon
      aria-hidden="true"
      className={cn("size-4 flex-none text-(--color-zinc-600)", className)}
    />
  );
};

/**
 * Shows on hover what the role allows. A finger or the keyboard does not reach it, so the same text
 * always stands in the panel with the roles.
 */
export const RoleHint = ({
  role,
  children,
}: {
  role: Role;
  children?: ReactNode;
}) => (
  // Otherwise it stays under the menu of roles that opens next to it.
  <Tooltip disableHoverableContent>
    <TooltipTrigger asChild>
      <span className="inline-flex items-center gap-1.5">
        <RoleIcon role={role} />
        {children}
      </span>
    </TooltipTrigger>
    <TooltipContent className="max-w-64" sideOffset={6}>
      {MEMBERS_STRINGS.roleAccess[role]}
    </TooltipContent>
  </Tooltip>
);
