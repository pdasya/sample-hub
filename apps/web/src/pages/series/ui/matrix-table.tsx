import { useTable } from "@tanstack/react-table";
import { Fragment, useMemo } from "react";

import type { Schema } from "@shared/api";

import { SERIES_STRINGS } from "../config/strings";
import { MATRIX_FEATURES, matrixColumns } from "./matrix-columns";

/**
 * All rows are in the page, so that the browser's search finds a sample and printing has all of
 * them. The table scrolls inside its own frame: only then can both the header and the first column
 * stay in place.
 */
export const MatrixTable = ({
  matrix: { series, steps, samples },
}: {
  matrix: Schema<"SeriesMatrix">;
}) => {
  const columns = useMemo(
    () => matrixColumns({ series, steps }),
    [series, steps],
  );
  const table = useTable({
    features: MATRIX_FEATURES,
    columns,
    data: samples,
    getRowId: ({ id }) => id,
  });

  return (
    <div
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
            <tr key={row.id} className="group">
              {row.getAllCells().map((cell) => (
                <Fragment key={cell.id}>
                  <table.FlexRender cell={cell} />
                </Fragment>
              ))}
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
};
