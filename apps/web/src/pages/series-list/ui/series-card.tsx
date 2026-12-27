import { LockIcon, type LucideIcon, UserIcon, UsersIcon } from "lucide-react";

import type { Schema } from "@shared/api";

import { SERIES_LIST_STRINGS } from "../config/strings";

const ACCESS_ICONS: Record<Schema<"GroupAccess">, LucideIcon> = {
  none: LockIcon,
  view: UsersIcon,
  edit: UsersIcon,
};

const ICON = "size-3.5 flex-none text-(--color-zinc-600)";

export const SeriesCard = ({
  series: { name, formula, owner, group_access: groupAccess },
  isMine,
  isShared,
}: {
  series: Schema<"SeriesSummary">;
  isMine: boolean;
  /** In a personal space the owner and the access are the same for every series. */
  isShared: boolean;
}) => {
  const AccessIcon = ACCESS_ICONS[groupAccess];

  return (
    <li className="flex min-w-0 flex-col gap-2.5 rounded-xl border bg-card px-4 py-3.5 text-card-foreground shadow-card">
      <h2 className="m-0 text-[15px] font-semibold wrap-anywhere">
        <bdi>{name}</bdi>
      </h2>
      <p className="m-0 text-[13px] wrap-anywhere text-(--color-zinc-700)">
        {formula ?? SERIES_LIST_STRINGS.noFormula}
      </p>
      {isShared && (
        <dl className="m-0 mt-auto flex flex-col gap-1.5 border-t pt-2.5 text-[13px] text-(--color-zinc-700)">
          <div className="flex items-center gap-1.5">
            <dt className="flex-none">
              <UserIcon aria-hidden="true" className={ICON} />
              <span className="sr-only">{SERIES_LIST_STRINGS.owner}</span>
            </dt>
            <dd className="m-0 min-w-0 wrap-anywhere">
              {isMine ? SERIES_LIST_STRINGS.you : <bdi>{owner.name}</bdi>}
            </dd>
          </div>
          <div className="flex items-center gap-1.5">
            <dt className="flex-none">
              <AccessIcon aria-hidden="true" className={ICON} />
              <span className="sr-only">{SERIES_LIST_STRINGS.access}</span>
            </dt>
            <dd className="m-0 min-w-0">
              {SERIES_LIST_STRINGS.groupAccess[groupAccess]}
            </dd>
          </div>
        </dl>
      )}
    </li>
  );
};
