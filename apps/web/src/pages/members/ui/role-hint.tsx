import type { ReactNode } from "react";

import type { Schema } from "@shared/api";
import { RoleIcon } from "@shared/ui/role-icon";
import { Tooltip, TooltipContent, TooltipTrigger } from "@shared/ui/tooltip";

import { MEMBERS_STRINGS } from "../config/strings";

/**
 * Shows on hover what the role allows. A finger or the keyboard does not reach it, so the same text
 * always stands in the panel with the roles.
 */
export const RoleHint = ({
  role,
  children,
}: {
  role: Schema<"Role">;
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
