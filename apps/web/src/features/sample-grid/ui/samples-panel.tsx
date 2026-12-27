import { useDeferredValue, useMemo } from "react";

import { Field } from "@shared/ui/field";
import { Panel } from "@shared/ui/layout";

import { SAMPLE_GRID_STRINGS } from "../config/strings";
import { MAX_COMBINATIONS } from "../model/parameter-values";
import {
  type GridParameterDraft,
  GridState,
  labelOf,
  readFirstNumber,
  type SampleGrid,
  type SamplesDraft,
} from "../model/sample-grid";
import { type Problems, SampleField } from "../model/sample-problems";
import { CombinationTables } from "./combination-table";

const STRINGS = SAMPLE_GRID_STRINGS.samples;
const SHOWN_LABELS = 3;

const shownName = (parameters: readonly GridParameterDraft[], index: number) =>
  parameters[index]?.name.trim() || SAMPLE_GRID_STRINGS.parameter(index + 1);

const summary = (
  { combinations, sampleCount }: SampleGrid,
  { labelPattern, firstNumber }: SamplesDraft,
  takenCount: number,
) => {
  const start = readFirstNumber(firstNumber);
  const first = start === undefined ? undefined : labelOf(labelPattern, start);
  const last =
    start === undefined
      ? undefined
      : labelOf(labelPattern, start + sampleCount - 1);
  const leftOut = combinations.length - sampleCount;

  return [
    first === undefined || last === undefined || sampleCount === 0
      ? STRINGS.count(sampleCount)
      : `${STRINGS.count(sampleCount)}, ${STRINGS.labels(first, last)}`,
    ...(takenCount > 0 ? [STRINGS.takenCount(takenCount)] : []),
    ...(leftOut > 0 ? [STRINGS.leftOut(leftOut)] : []),
  ].join(" · ");
};

/** What keeps the grid from being shown, or what the samples will not have. */
const Notes = ({
  parameters,
  grid,
  emptyText,
}: {
  parameters: readonly GridParameterDraft[];
  grid: SampleGrid;
  emptyText: string;
}) => {
  const notes = [];

  switch (grid.state) {
    case GridState.Empty:
      notes.push(emptyText);
      break;
    case GridState.TooMany:
      notes.push(STRINGS.tooMany(grid.total, MAX_COMBINATIONS));
      break;
    case GridState.Unfinished:
      notes.push(
        ...parameters.flatMap(({ key }, index) => {
          const problem = grid.read.get(key)?.problem;

          return problem === undefined
            ? []
            : [STRINGS.unfinished(shownName(parameters, index), problem.text)];
        }),
      );
      break;
    case GridState.Ready: {
      const known = new Set(grid.parameters.map(({ index }) => index));
      const unknown = parameters
        .map((_, index) => index)
        .filter((index) => !known.has(index))
        .map((index) => shownName(parameters, index));

      if (unknown.length > 0) {
        notes.push(STRINGS.unknown(unknown));
      }
    }
  }

  return notes.map((note, index) => (
    <p key={index} className="mt-4 mb-0 text-(--color-zinc-600)">
      {note}
    </p>
  ));
};

export const SamplesPanel = ({
  parameters,
  samples,
  grid,
  takenLabels,
  isUnchecked,
  problems,
  emptyText,
  onChange,
  onToggle,
}: {
  parameters: readonly GridParameterDraft[];
  samples: SamplesDraft;
  grid: SampleGrid;
  takenLabels: readonly string[];
  /** It is not known whether the IDs are free. */
  isUnchecked: boolean;
  problems: Problems;
  /** Shown until a parameter has values. */
  emptyText: string;
  /** `corrected` are the fields whose problem no longer has to be shown. */
  onChange: (
    part: { samples: SamplesDraft },
    corrected: readonly string[],
  ) => void;
  /** With the key of a combination. Stays the same function. */
  onToggle: (key: string) => void;
}) => {
  const taken = useMemo(() => new Set(takenLabels), [takenLabels]);
  // Up to 1000 cells are drawn after the typed letter, not before it.
  const shown = useDeferredValue(
    useMemo(
      () => ({
        parameters: grid.parameters,
        combinations: grid.combinations,
        labelPattern: samples.labelPattern,
        takenLabels: taken,
      }),
      [grid, samples.labelPattern, taken],
    ),
  );
  const isReady = grid.state === GridState.Ready;

  return (
    <Panel
      title={STRINGS.title}
      subtitle={STRINGS.subtitle}
      action={
        // Always there, because a new element with this role is not read out.
        <span role="status" className="text-[13px] font-medium">
          {isReady && summary(grid, samples, takenLabels.length)}
        </span>
      }
    >
      {grid.state !== GridState.Empty && (
        <>
          <div className="mt-4 grid items-start gap-4 sm:grid-cols-[minmax(0,1fr)_9rem] md:max-w-xl">
            <Field
              label={STRINGS.labelPattern}
              error={
                problems.get(SampleField.LabelPattern) ??
                (takenLabels.length > 0
                  ? STRINGS.taken(
                      takenLabels.slice(0, SHOWN_LABELS),
                      Math.max(takenLabels.length - SHOWN_LABELS, 0),
                    )
                  : undefined)
              }
              type="text"
              name="sample-ids"
              autoComplete="off"
              autoCapitalize="off"
              spellCheck={false}
              className="h-10 bg-background font-mono"
              placeholder={STRINGS.labelPlaceholder}
              value={samples.labelPattern}
              onChange={({ target }) => {
                onChange(
                  { samples: { ...samples, labelPattern: target.value } },
                  [SampleField.LabelPattern],
                );
              }}
            />
            <Field
              label={STRINGS.firstNumber}
              error={problems.get(SampleField.FirstNumber)}
              type="text"
              name="first-number"
              autoComplete="off"
              inputMode="numeric"
              className="h-10 bg-background font-mono"
              value={samples.firstNumber}
              onChange={({ target }) => {
                onChange(
                  { samples: { ...samples, firstNumber: target.value } },
                  [SampleField.FirstNumber],
                );
              }}
            />
          </div>
          <p className="mt-2 mb-0 text-[13px] text-(--color-zinc-600)">
            {STRINGS.labelHelp}
          </p>
          {isUnchecked && (
            <p className="mt-2 mb-0 text-[13px] font-medium">
              {STRINGS.unchecked}
            </p>
          )}
        </>
      )}
      <Notes parameters={parameters} grid={grid} emptyText={emptyText} />
      {isReady && <CombinationTables {...shown} onToggle={onToggle} />}
    </Panel>
  );
};
