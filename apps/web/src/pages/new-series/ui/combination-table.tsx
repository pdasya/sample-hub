import { type KeyboardEvent, memo, useState } from "react";

import { cn } from "@shared/lib/utils";

import { NEW_SERIES_STRINGS } from "../config/strings";
import { NO_UNIT } from "../model/draft";
import {
  type Combination,
  type GridParameter,
  labelOf,
  padNumber,
} from "../model/sample-grid";

const STRINGS = NEW_SERIES_STRINGS.samples;

const nameOf = ({ parameter: { name, unit } }: GridParameter) =>
  unit === "" || unit === NO_UNIT ? name.trim() : `${name.trim()}, ${unit}`;

const describe = (
  parameters: readonly GridParameter[],
  indexes: readonly number[],
) =>
  parameters
    .map(({ parameter: { name, unit }, values }, place) => {
      const value = values[indexes[place] ?? 0] ?? "";

      return STRINGS.value(
        name.trim(),
        unit === "" || unit === NO_UNIT ? value : `${value} ${unit}`,
      );
    })
    .join(", ");

/** The cell that an arrow key leads to, also in the next table. */
const findNeighbour = (
  { key }: KeyboardEvent,
  frame: HTMLElement,
  cell: HTMLTableCellElement,
) => {
  const rows = [...frame.querySelectorAll<HTMLTableRowElement>("tbody tr")];
  const row = rows.findIndex((one) => one.contains(cell));

  switch (key) {
    case "ArrowLeft":
      return cell.previousElementSibling;
    case "ArrowRight":
      return cell.nextElementSibling;
    case "ArrowUp":
      return rows[row - 1]?.cells[cell.cellIndex];
    case "ArrowDown":
      return rows[row + 1]?.cells[cell.cellIndex];
    default:
      return undefined;
  }
};

const moveFocus = (event: KeyboardEvent<HTMLElement>) => {
  const cell =
    event.target instanceof Element ? event.target.closest("td") : null;
  const button =
    cell &&
    findNeighbour(event, event.currentTarget, cell)?.querySelector("button");

  if (button) {
    event.preventDefault();
    button.focus();
  }
};

const Cell = ({
  combination: { key, indexes, isLeftOut, number },
  isTabStop,
  parameters,
  labelPattern,
  takenLabels,
  onFocus,
  onToggle,
}: {
  combination: Combination;
  isTabStop: boolean;
  parameters: readonly GridParameter[];
  labelPattern: string;
  takenLabels: ReadonlySet<string>;
  onFocus: (key: string) => void;
  onToggle: (key: string) => void;
}) => {
  const values = describe(parameters, indexes);
  const label =
    number === undefined ? undefined : labelOf(labelPattern, number);
  const isTaken = label !== undefined && takenLabels.has(label);
  const text =
    label === undefined
      ? values
      : (isTaken ? STRINGS.cellTaken : STRINGS.cell)(values, label);

  return (
    <td className="p-0">
      <button
        type="button"
        tabIndex={isTabStop ? 0 : -1}
        aria-pressed={!isLeftOut}
        aria-label={text}
        title={text}
        className={cn(
          "block h-7 w-full min-w-9 scroll-mt-8 scroll-ml-32 rounded-md border px-1 font-mono text-[11px] font-medium outline-none focus-visible:ring-[3px] focus-visible:ring-ring disabled:opacity-50",
          isLeftOut
            ? "border-dashed border-(--color-zinc-400) bg-background"
            : "border-primary bg-primary text-primary-foreground",
          isTaken &&
            "border-destructive bg-background text-destructive line-through",
        )}
        onFocus={() => {
          onFocus(key);
        }}
        onClick={() => {
          onToggle(key);
        }}
      >
        {number !== undefined && padNumber(labelPattern, number)}
      </button>
    </td>
  );
};

/** The first parameter gives the columns and the second the rows, one table for the rest. */
export const CombinationTables = memo(
  ({
    parameters,
    combinations,
    labelPattern,
    takenLabels,
    onToggle,
  }: {
    parameters: readonly GridParameter[];
    combinations: readonly Combination[];
    labelPattern: string;
    takenLabels: ReadonlySet<string>;
    onToggle: (key: string) => void;
  }) => {
    // One tab stop for all cells, or the way to the rest of the form would be up to 1000 keys long.
    const [focusedKey, setFocusedKey] = useState<string>();
    const tabStop =
      combinations.find(({ key }) => key === focusedKey) ?? combinations[0];
    const [columns, rows, ...others] = parameters;

    if (columns === undefined) {
      return null;
    }
    // The last parameter changes first, so all combinations of the others stand side by side.
    const tableCount = others.reduce(
      (count, { values }) => count * values.length,
      1,
    );
    const rowValues = rows?.values ?? [undefined];

    return (
      // Not higher than the window, so that the numbers and the fields can be seen together.
      <div
        onKeyDown={moveFocus}
        className="mt-4 flex max-h-112 flex-col gap-4 overflow-auto pb-1"
      >
        {Array.from({ length: tableCount }, (_, table) => {
          const title = describe(
            others,
            combinations[table]?.indexes.slice(2) ?? [],
          );

          return (
            <table
              key={table}
              role="grid"
              aria-label={title === "" ? STRINGS.title : title}
              className="w-max border-separate border-spacing-[3px]"
            >
              {title !== "" && (
                <caption className="pb-1 text-left text-[13px] font-medium">
                  {title}
                </caption>
              )}
              <thead>
                <tr>
                  <th
                    scope="col"
                    className="sticky left-0 bg-card pr-2 text-left text-xs font-medium whitespace-nowrap text-(--color-zinc-600)"
                  >
                    {rows === undefined
                      ? nameOf(columns)
                      : `${nameOf(rows)} \\ ${nameOf(columns)}`}
                  </th>
                  {columns.values.map((value) => (
                    <th
                      key={value}
                      scope="col"
                      className="px-0.5 font-mono text-[11px] font-medium text-(--color-zinc-600)"
                    >
                      {value}
                    </th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rowValues.map((rowValue, row) => (
                  <tr key={rowValue ?? ""}>
                    <th
                      scope="row"
                      className="sticky left-0 bg-card pr-2 text-left font-mono text-xs font-medium whitespace-nowrap"
                    >
                      {rowValue}
                    </th>
                    {columns.values.map((value, column) => {
                      const combination =
                        combinations[
                          (column * rowValues.length + row) * tableCount + table
                        ];

                      return (
                        combination && (
                          <Cell
                            key={value}
                            combination={combination}
                            isTabStop={combination === tabStop}
                            onFocus={setFocusedKey}
                            parameters={parameters}
                            labelPattern={labelPattern}
                            takenLabels={takenLabels}
                            onToggle={onToggle}
                          />
                        )
                      );
                    })}
                  </tr>
                ))}
              </tbody>
            </table>
          );
        })}
      </div>
    );
  },
);
