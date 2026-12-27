import { FlexRender, type Row, useTable } from "@tanstack/react-table";
import { Fragment, memo, type RefObject, useMemo } from "react";

import type { Schema } from "@shared/api";

import { SERIES_STRINGS } from "../config/strings";
import { type ChosenCell, ChosenStepContext } from "./chosen-cell";
import {
  type ChooseCell,
  MATRIX_FEATURES,
  matrixColumns,
} from "./matrix-columns";

/**
 * Drawn again only when its own data, its own chosen cell or the columns change. The row alone does
 * not show the last: it stays the same object.
 */
const MatrixRow = memo(
  ({
    row,
    chosenStepId,
  }: {
    row: Row<typeof MATRIX_FEATURES, Schema<"MatrixSampleSummary">>;
    columns: ReturnType<typeof matrixColumns>;
    chosenStepId: string | null;
  }) => {
    return (
      <ChosenStepContext value={chosenStepId}>
        <tr className="group">
          {row.getAllCells().map((cell) => (
            <Fragment key={cell.id}>
              <FlexRender cell={cell} />
            </Fragment>
          ))}
        </tr>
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

  return (
    <div
      ref={frame}
      role="region"
      aria-label={SERIES_STRINGS.matrix}
      // `relative` clips the texts for screen readers, which would stretch the page otherwise.
      // The tab index lets the arrow keys scroll the table.
      tabIndex={0}
      className="relative max-h-[max(24rem,calc(100dvh-13rem))] w-fit max-w-full overflow-auto rounded-xl border bg-card text-card-foreground shadow-card print:max-h-none print:overflow-visible"
    >
      <table className="border-separate border-spacing-0 text-[13px]">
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
          {table.getRowModel().rows.map((row) => (
            <MatrixRow
              key={row.id}
              row={row}
              columns={columns}
              chosenStepId={chosen?.sampleId === row.id ? chosen.stepId : null}
            />
          ))}
        </tbody>
      </table>
    </div>
  );
};
