import { type Cell, type Row, useTable } from "@tanstack/react-table";
import {
  type FocusEvent,
  Fragment,
  memo,
  type RefObject,
  useMemo,
  useState,
} from "react";

import type { Schema } from "@shared/api";

import { SERIES_STRINGS } from "../config/strings";
import { findCell, scrollToCell, walkCells } from "../lib/walk-cells";
import {
  type ChosenCell,
  ChosenStepContext,
  TabStopStepContext,
} from "./chosen-cell";
import {
  type ChooseCell,
  MATRIX_FEATURES,
  matrixColumns,
} from "./matrix-columns";

type MatrixSample = Schema<"MatrixSampleSummary">;

/**
 * Calls the function of the column. `FlexRender` would take it for a component, and new columns
 * would then replace every button, so that the keyboard loses its place when the matrix is loaded
 * again.
 */
const drawCell = (cell: Cell<typeof MATRIX_FEATURES, MatrixSample>) => {
  const draw = cell.column.columnDef.cell;

  return typeof draw === "function" ? draw(cell.getContext()) : draw;
};

/**
 * Drawn again only when its own data, its own marked cells or the columns change. The row alone
 * does not show the last: it stays the same object.
 */
const MatrixRow = memo(
  ({
    row,
    chosenStepId,
    tabStopStepId,
  }: {
    row: Row<typeof MATRIX_FEATURES, MatrixSample>;
    columns: ReturnType<typeof matrixColumns>;
    chosenStepId: string | null;
    tabStopStepId: string | null;
  }) => {
    return (
      <ChosenStepContext value={chosenStepId}>
        <TabStopStepContext value={tabStopStepId}>
          <tr className="group">
            {row.getAllCells().map((cell) => (
              <Fragment key={cell.id}>{drawCell(cell)}</Fragment>
            ))}
          </tr>
        </TabStopStepContext>
      </ChosenStepContext>
    );
  },
);

/**
 * All rows are in the page, so that the browser's search finds a sample and printing has all of
 * them. The table scrolls inside its own frame: only then can both the header and the first column
 * stay in place.
 */
export const MatrixTable = ({
  matrix: { series, steps, samples },
  frame,
  chosen,
  onChoose,
}: {
  matrix: Schema<"SeriesMatrix">;
  /** The element that scrolls. */
  frame: RefObject<HTMLDivElement | null>;
  chosen: ChosenCell | null;
  /** Has to stay the same, or every cell is drawn again. */
  onChoose: ChooseCell;
}) => {
  const columns = useMemo(
    () => matrixColumns({ series, steps, onChoose }),
    [series, steps, onChoose],
  );
  const table = useTable({
    features: MATRIX_FEATURES,
    columns,
    data: samples,
    getRowId: ({ id }) => id,
  });
  const { rows } = table.getRowModel();
  const hasCells = steps.length > 0;
  const [lastFocused, setLastFocused] = useState<ChosenCell | null>(null);
  // The first cell, if the last one is gone from the matrix.
  const tabStop =
    lastFocused !== null &&
    rows.some(({ id }) => id === lastFocused.sampleId) &&
    steps.some(({ id }) => id === lastFocused.stepId)
      ? lastFocused
      : { sampleId: rows[0]?.id, stepId: steps[0]?.id ?? null };

  const rememberCell = ({ currentTarget, target }: FocusEvent<HTMLElement>) => {
    const found = findCell(target);
    const row = rows[found?.row.sectionRowIndex ?? -1];
    const stepId = row?.getAllCells()[found?.cell.cellIndex ?? -1]?.column.id;

    if (found === null || row === undefined || stepId === undefined) {
      return;
    }
    setLastFocused({ sampleId: row.id, stepId });

    // Not for a click: the cell would move away from under the mouse.
    if (target.matches(":focus-visible")) {
      scrollToCell(currentTarget, found.cell);
    }
  };

  return (
    <div
      ref={frame}
      // Without cells to walk, the arrow keys scroll the table.
      {...(!hasCells && {
        role: "region",
        "aria-label": SERIES_STRINGS.matrix,
        tabIndex: 0,
      })}
      onFocus={rememberCell}
      onKeyDown={(event) => {
        // The sample and its parameters come before the steps.
        walkCells(event, 1 + series.parameters.length);
      }}
      // `relative` clips the texts for screen readers, which would stretch the page otherwise.
      className="relative max-h-[max(24rem,calc(100dvh-13rem))] w-fit max-w-full overflow-auto rounded-xl border bg-card text-card-foreground shadow-card print:max-h-none print:overflow-visible"
    >
      <table
        // A screen reader leaves the arrow keys to a grid, and keeps those of a table for itself.
        {...(hasCells && {
          role: "grid",
          "aria-label": SERIES_STRINGS.matrix,
        })}
        className="border-separate border-spacing-0 text-[13px]"
      >
        <thead>
          {table.getHeaderGroups().map((group) => (
            <tr key={group.id}>
              {group.headers.map((header) => (
                <Fragment key={header.id}>
                  <table.FlexRender header={header} />
                </Fragment>
              ))}
            </tr>
          ))}
        </thead>
        <tbody>
          {rows.map((row) => (
            <MatrixRow
              key={row.id}
              row={row}
              columns={columns}
              chosenStepId={chosen?.sampleId === row.id ? chosen.stepId : null}
              tabStopStepId={
                tabStop.sampleId === row.id ? tabStop.stepId : null
              }
            />
          ))}
        </tbody>
      </table>
    </div>
  );
};
