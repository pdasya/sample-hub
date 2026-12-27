import type { Schema } from "@shared/api";

import { SERIES_STRINGS } from "../config/strings";

type CellStatus = Schema<"CellStatus">;

const MARKS: Record<CellStatus, { sign: string; className: string }> = {
  done: {
    sign: "✓",
    className:
      "border-success-border bg-success-background text-success-foreground",
  },
  in_progress: {
    sign: "•••",
    className: "border-info-border bg-info-background text-info-foreground",
  },
  to_do: { sign: "", className: "border-dashed border-(--color-zinc-300)" },
  redo: {
    sign: "!",
    className:
      "border-warning-border bg-warning-background text-warning-badge-foreground",
  },
  skipped: {
    sign: "–",
    className: "border-transparent text-(--color-zinc-600)",
  },
};

const MARK =
  "inline-flex h-6.5 w-7.5 items-center justify-center rounded-md border align-middle text-xs font-semibold";

/** Signs instead of SVG icons, because a large series has ten thousand of them. */
export const StatusMark = ({
  status,
  isDropped = false,
}: {
  status: CellStatus;
  isDropped?: boolean;
}) => {
  const { sign, className } = MARKS[status];

  return (
    <span className={`${MARK} ${className} ${isDropped ? "opacity-50" : ""}`}>
      <span aria-hidden="true">{sign}</span>
      <span className="sr-only">{SERIES_STRINGS.statuses[status]}</span>
    </span>
  );
};

const LEGEND_ORDER: readonly CellStatus[] = [
  "done",
  "in_progress",
  "to_do",
  "redo",
  "skipped",
];

/** Hidden from screen readers, which hear the name of the status in each cell. */
export const StatusLegend = () => (
  <ul
    aria-hidden="true"
    className="m-0 flex list-none flex-wrap gap-x-3.5 gap-y-1.5 p-0 text-xs text-(--color-zinc-700)"
  >
    {LEGEND_ORDER.map((status) => (
      <li key={status} className="inline-flex items-center gap-1.5">
        <StatusMark status={status} />
        {SERIES_STRINGS.statuses[status]}
      </li>
    ))}
  </ul>
);
