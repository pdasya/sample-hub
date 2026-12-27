import { CrownIcon, EyeIcon, type LucideIcon, PencilIcon } from "lucide-react";

import type { Schema } from "../api";
import { cn } from "../lib/utils";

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
