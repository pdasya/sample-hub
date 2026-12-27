import { createColumnHelper, tableFeatures } from "@tanstack/react-table";
import { type ReactNode, useContext } from "react";

import type { Schema } from "@shared/api";
import { cn } from "@shared/lib/utils";

import { SERIES_STRINGS } from "../config/strings";
import {
  type ChosenCell,
  ChosenStepContext,
  TabStopStepContext,
} from "./chosen-cell";
import { StatusButton } from "./status-mark";

type MatrixSample = Schema<"MatrixSampleSummary">;

/** The unit of a plain number in the API. */
export const NO_UNIT = "1";

export const MATRIX_FEATURES = tableFeatures({});

export type ChooseCell = (cell: ChosenCell, button: HTMLButtonElement) => void;

const helper = createColumnHelper<typeof MATRIX_FEATURES, MatrixSample>();

// The lines belong to the cells and not to the rows, because those of a row scroll away from under
// a sticky cell.
const HEADER = "sticky top-0 z-10 border-b bg-card px-2 py-2 font-medium";
const CELL = "border-b border-(--color-zinc-100) bg-card group-hover:bg-muted";
const FIRST_COLUMN = "sticky left-0 border-r pl-4 text-left";
// Put together once, because a large series has ten thousand cells.
// Above the marks of a dropped sample, which `opacity` lifts, and below the header.
const SAMPLE_CELL = cn(CELL, FIRST_COLUMN, "z-1 py-1 pr-3 font-medium");
const VALUE_CELL = cn(
  CELL,
  "px-2 py-1 text-right font-mono text-xs whitespace-nowrap text-(--color-zinc-700)",
);
const STATUS_CELL = cn(CELL, "px-1 py-0.75 text-center");

const ColumnHeader = ({
  className,
  children,
}: {
  className: string;
  children: ReactNode;
}) => (
  <th scope="col" className={cn(HEADER, className)}>
    {children}
  </th>
);

const StepHeader = ({
  name,
  isOptional,
  percent,
}: {
  name: string;
  isOptional: boolean;
  percent: number | null;
}) => (
  <ColumnHeader className="min-w-18 text-center align-bottom text-(--color-zinc-700)">
    <span className="mx-auto block max-w-28 text-xs wrap-break-word">
      <bdi>{name}</bdi>
    </span>
    {isOptional && (
      <span className="block text-[11px] font-normal text-(--color-zinc-600)">
        {SERIES_STRINGS.optional}
      </span>
    )}
    <span
      aria-hidden="true"
      className="mx-1.5 mt-1 block h-1 overflow-hidden rounded-full bg-muted"
    >
      <span
        className="block h-full bg-success-foreground"
        style={{ width: `${String(percent ?? 0)}%` }}
      />
    </span>
    <span className="block font-mono text-[11px] font-normal text-(--color-zinc-600)">
      {percent === null ? (
        <>
          <span aria-hidden="true">–</span>
          <span className="sr-only">{SERIES_STRINGS.noPercent}</span>
        </>
      ) : (
        <>
          {SERIES_STRINGS.percent(percent)}
          <span className="sr-only"> {SERIES_STRINGS.done}</span>
        </>
      )}
    </span>
  </ColumnHeader>
);

const SampleHeader = ({
  sample: { label, drop_reason: dropReason },
}: {
  sample: MatrixSample;
}) => (
  <th scope="row" className={SAMPLE_CELL}>
    <div className="w-max max-w-[40vw] wrap-anywhere sm:max-w-72">
      <bdi className="mr-2 font-mono text-xs">{label}</bdi>
      {dropReason !== null && (
        <span
          title={dropReason}
          className="inline-block text-[11px] font-normal text-(--color-zinc-600)"
        >
          {SERIES_STRINGS.dropped}
          <span className="sr-only">: {dropReason}</span>
        </span>
      )}
    </div>
  </th>
);

const ValueCell = ({ value }: { value: string | undefined }) => (
  <td className={VALUE_CELL}>
    {value ?? (
      <>
        <span aria-hidden="true">–</span>
        <span className="sr-only">{SERIES_STRINGS.unknownValue}</span>
      </>
    )}
  </td>
);

const StatusCell = ({
  sample,
  step,
  status,
  onChoose,
}: {
  sample: MatrixSample;
  step: Schema<"SeriesStepSummary">;
  status: Schema<"CellStatus">;
  onChoose: ChooseCell;
}) => (
  <StatusButton
    status={status}
    name={SERIES_STRINGS.cell.open(
      sample.label,
      step.name,
      SERIES_STRINGS.statuses[status],
    )}
    cell={{ sampleId: sample.id, stepId: step.id }}
    isDropped={sample.drop_reason !== null}
    isChosen={useContext(ChosenStepContext) === step.id}
    isTabStop={useContext(TabStopStepContext) === step.id}
    onChoose={onChoose}
  />
);

/** Each column draws its whole `th` and `td`: the sample, the parameters, then the steps. */
export const matrixColumns = ({
  series,
  steps,
  onChoose,
}: Pick<Schema<"SeriesMatrix">, "series" | "steps"> & {
  onChoose: ChooseCell;
}) =>
  helper.columns([
    helper.accessor("label", {
      header: () => (
        <ColumnHeader
          className={cn(
            FIRST_COLUMN,
            "z-20 align-bottom text-(--color-zinc-600)",
          )}
        >
          {SERIES_STRINGS.sample}
        </ColumnHeader>
      ),
      cell: ({ row }) => <SampleHeader sample={row.original} />,
    }),
    ...series.parameters.map(({ id, name, unit }) =>
      helper.accessor(
        ({ values }) =>
          values.find(({ parameter_id }) => parameter_id === id)?.value,
        {
          id,
          header: () => (
            <ColumnHeader className="text-right align-bottom text-(--color-zinc-600)">
              <span className="ml-auto block max-w-32 wrap-break-word">
                <bdi>{name}</bdi>
                {unit !== NO_UNIT && `, ${unit}`}
              </span>
            </ColumnHeader>
          ),
          cell: ({ getValue }) => <ValueCell value={getValue()} />,
        },
      ),
    ),
    // The cells of a sample are in the order of the steps of the matrix.
    ...steps.flatMap(({ id, completion }, index) => {
      const step = series.steps.find((other) => other.id === id);

      return step === undefined
        ? []
        : [
            helper.accessor(({ cells }) => cells[index]?.status, {
              id,
              header: () => (
                <StepHeader
                  name={step.name}
                  isOptional={step.is_optional}
                  percent={completion.percent}
                />
              ),
              cell: ({ row, getValue }) => {
                const status = getValue();

                return (
                  <td className={STATUS_CELL}>
                    {status !== undefined && (
                      <StatusCell
                        sample={row.original}
                        step={step}
                        status={status}
                        onChoose={onChoose}
                      />
                    )}
                  </td>
                );
              },
            }),
          ];
    }),
  ]);
