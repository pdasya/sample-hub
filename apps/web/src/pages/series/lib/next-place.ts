/** Counted from 0, only over the cells that the keyboard walks. */
export interface Place {
  row: number;
  column: number;
}

interface Size {
  rows: number;
  columns: number;
  /** How many rows PageUp and PageDown go. */
  page: number;
}

const ARROWS = new Map<string, Place>([
  ["ArrowUp", { row: -1, column: 0 }],
  ["ArrowDown", { row: 1, column: 0 }],
  ["ArrowLeft", { row: 0, column: -1 }],
  ["ArrowRight", { row: 0, column: 1 }],
]);

const clamp = (value: number, count: number) =>
  Math.min(Math.max(value, 0), count - 1);

const jump = (
  key: string,
  { row, column }: Place,
  { rows, columns, page }: Size,
): Place | null => {
  switch (key) {
    case "Home":
      return { row, column: 0 };
    case "End":
      return { row, column: columns - 1 };
    case "PageUp":
      return { row: clamp(row - page, rows), column };
    case "PageDown":
      return { row: clamp(row + page, rows), column };
    default:
      return null;
  }
};

const jumpToCorner = (key: string, { rows, columns }: Size): Place | null => {
  switch (key) {
    case "Home":
      return { row: 0, column: 0 };
    case "End":
      return { row: rows - 1, column: columns - 1 };
    default:
      return null;
  }
};

/**
 * Where a key leads in a grid, as in the grid pattern of the ARIA Authoring Practices Guide:
 * https://www.w3.org/WAI/ARIA/apg/patterns/grid/. Null leaves the key to the browser. So an arrow
 * at the edge scrolls, for example to the columns before the first cell.
 */
export const nextPlace = (
  { key, ctrlKey }: { key: string; ctrlKey: boolean },
  from: Place,
  size: Size,
): Place | null => {
  if (ctrlKey) {
    return jumpToCorner(key, size);
  }
  const arrow = ARROWS.get(key);

  if (arrow === undefined) {
    return jump(key, from, size);
  }
  const row = from.row + arrow.row;
  const column = from.column + arrow.column;
  const isInside =
    row === clamp(row, size.rows) && column === clamp(column, size.columns);

  return isInside ? { row, column } : null;
};
