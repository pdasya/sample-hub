import type { Schema } from "@shared/api";

import { SERIES_STRINGS } from "../config/strings";
import type { ChosenCell } from "./chosen-cell";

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
  to_do: { sign: "", className: "border-dashed border-(--color-zinc-500)" },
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
const BUTTON =
  "cursor-pointer p-0 outline-offset-1 outline-foreground focus-visible:ring-[3px] focus-visible:ring-ring focus-visible:outline-none aria-[current]:outline-2";

/**
 * A cell of the matrix. The mark itself is the button, with a sign and not an SVG icon, because a
 * large series has ten thousand of them.
 */
export const StatusButton = ({
  status,
  name,
  cell,
  isDropped,
  isChosen,
  isTabStop,
  onChoose,
}: {
  status: CellStatus;
  /** The sample, the step and the status. */
  name: string;
  cell: ChosenCell;
  isDropped: boolean;
  isChosen: boolean;
  /** Only one cell of the matrix is: the arrow keys lead to the others. */
  isTabStop: boolean;
  onChoose: (cell: ChosenCell, button: HTMLButtonElement) => void;
}) => {
  const { sign, className } = MARKS[status];

  return (
    <button
      type="button"
      aria-label={name}
      aria-current={isChosen || undefined}
      tabIndex={isTabStop ? 0 : -1}
      onClick={({ currentTarget }) => {
        onChoose(cell, currentTarget);
      }}
      className={`${MARK} ${BUTTON} ${className} ${isDropped && !isChosen ? "opacity-50" : ""}`}
    >
      {sign}
    </button>
  );
};

const LEGEND_ORDER: readonly CellStatus[] = [
  "done",
  "in_progress",
  "to_do",
  "redo",
  "skipped",
];

/** Hidden from screen readers, which hear the status in the name of each cell. */
export const StatusLegend = () => (
  <ul
    aria-hidden="true"
    className="m-0 flex list-none flex-wrap gap-x-3.5 gap-y-1.5 p-0 text-xs text-(--color-zinc-700)"
  >
    {LEGEND_ORDER.map((status) => (
      <li key={status} className="inline-flex items-center gap-1.5">
        <span className={`${MARK} ${MARKS[status].className}`}>
          {MARKS[status].sign}
        </span>
        {SERIES_STRINGS.statuses[status]}
      </li>
    ))}
  </ul>
);
