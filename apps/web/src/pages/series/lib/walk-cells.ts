import type { KeyboardEvent } from "react";

import { nextPlace } from "./next-place";

/** Room for the focus ring of a cell, in pixels. */
const CELL_MARGIN = 8;

/** The place of a status button in the table, or null for anything else in it. */
export const findCell = (target: EventTarget) => {
  const cell =
    target instanceof HTMLButtonElement ? target.closest("td") : null;
  const row = cell?.closest("tr");
  const body = row?.closest("tbody");

  return cell && row && body ? { cell, row, body } : null;
};

/** Below the header and beside the first column, which stay in place and would cover the cell. */
export const scrollToCell = (frame: HTMLElement, cell: HTMLElement) => {
  const corner = frame.querySelector("th");
  const top = (corner?.offsetHeight ?? 0) + CELL_MARGIN;
  const left = (corner?.offsetWidth ?? 0) + CELL_MARGIN;
  frame.style.scrollPadding = `${String(top)}px ${String(CELL_MARGIN)}px ${String(CELL_MARGIN)}px ${String(left)}px`;
  cell.scrollIntoView({ block: "nearest", inline: "nearest" });
};

/** One row less than fits below the header, so that one of those before stays in sight. */
const rowsOfPage = (
  frame: HTMLElement,
  body: HTMLElement,
  row: HTMLElement,
) => {
  const height = frame.clientHeight - body.offsetTop;

  return Math.max(1, Math.floor(height / row.offsetHeight) - 1);
};

/** Moves the focus to the cell that the key leads to. `firstColumn` is the first with a button. */
export const walkCells = (
  event: KeyboardEvent<HTMLElement>,
  firstColumn: number,
) => {
  const found = findCell(event.target);

  if (found === null || event.shiftKey || event.altKey || event.metaKey) {
    return;
  }
  const { cell, row, body } = found;
  const next = nextPlace(
    event,
    { row: row.sectionRowIndex, column: cell.cellIndex - firstColumn },
    {
      rows: body.rows.length,
      columns: row.cells.length - firstColumn,
      page: rowsOfPage(event.currentTarget, body, row),
    },
  );

  if (next === null) {
    return;
  }
  event.preventDefault();
  body.rows[next.row]?.cells[firstColumn + next.column]
    ?.querySelector("button")
    ?.focus({ preventScroll: true });
};
