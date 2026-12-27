import type { Schema } from "@shared/api";

import { canonical, readDecimal } from "./decimal";
import type { ParameterDraft, SeriesDraft } from "./draft";
import {
  MAX_COMBINATIONS,
  type ReadValues,
  readValues,
} from "./parameter-values";

const MAX_FIRST_NUMBER = 999_999;
/** The API leaves room for a number with more digits than places. */
const MAX_PATTERN_LENGTH = 90;

export interface SamplesDraft {
  /** With `#` for each digit of the number, such as `ABC-###`. */
  labelPattern: string;
  firstNumber: string;
  /** The keys of combinations that get no sample. Some may no longer be in the grid. */
  leftOut: ReadonlySet<string>;
}

export const NO_SAMPLES: SamplesDraft = {
  labelPattern: "",
  firstNumber: "1",
  leftOut: new Set(),
};

export interface GridParameter {
  parameter: ParameterDraft;
  /** Its place among all parameters of the series. */
  index: number;
  values: readonly string[];
}

export interface Combination {
  /** Made of the values, so that it stays left out when others are added. */
  key: string;
  /** For each parameter of the grid, the place of its value. */
  indexes: readonly number[];
  /** Null if it is left out: then it takes no number. */
  number: number | null;
}

export enum GridState {
  /** No parameter has values. */
  Empty = "empty",
  /** Some values are wrong or not typed to the end. */
  Unfinished = "unfinished",
  TooMany = "too_many",
  Ready = "ready",
}

export interface SampleGrid {
  state: GridState;
  /** Those with values. */
  parameters: readonly GridParameter[];
  /** What was read for each parameter of the series, by its key. */
  read: ReadonlyMap<string, ReadValues>;
  /** How many there would be, also when these are too many. */
  total: number;
  /** Only when ready. In the order of the numbers: the last parameter changes first, as in the API. */
  combinations: readonly Combination[];
  sampleCount: number;
}

export const readFirstNumber = (text: string) => {
  const number = /^\d{1,7}$/.test(text.trim()) ? Number(text) : undefined;

  return number !== undefined && number <= MAX_FIRST_NUMBER
    ? number
    : undefined;
};

export const hasOneNumberPlace = (pattern: string) =>
  pattern.match(/#+/g)?.length === 1;

export const isPatternTooLong = (pattern: string) =>
  [...pattern.trim()].length > MAX_PATTERN_LENGTH;

/** The API numbers the samples itself. This only shows beforehand what it will do. */
export const padNumber = (pattern: string, number: number) =>
  String(number).padStart(/#+/.exec(pattern)?.[0].length ?? 1, "0");

/** Undefined while the pattern has no place for the number. */
export const labelOf = (pattern: string, number: number) =>
  hasOneNumberPlace(pattern)
    ? pattern.trim().replace(/#+/, () => padNumber(pattern, number))
    : undefined;

const keyPart = ({ parameter }: GridParameter, value: string) => {
  const decimal = readDecimal(value);

  return `${parameter.key}=${decimal === undefined ? value : canonical(decimal)}`;
};

const stateOf = (
  read: ReadonlyMap<string, ReadValues>,
  parameters: readonly GridParameter[],
  total: number,
) => {
  if ([...read.values()].some(({ problem }) => problem !== undefined)) {
    return GridState.Unfinished;
  }

  if (parameters.length === 0) {
    return GridState.Empty;
  }

  return total > MAX_COMBINATIONS ? GridState.TooMany : GridState.Ready;
};

const combine = (parameters: readonly GridParameter[]) => {
  let combinations: { parts: string[]; indexes: number[] }[] = [
    { parts: [], indexes: [] },
  ];

  for (const parameter of parameters) {
    const parts = parameter.values.map((value) => keyPart(parameter, value));
    combinations = combinations.flatMap((begun) =>
      parts.map((part, index) => ({
        parts: [...begun.parts, part],
        indexes: [...begun.indexes, index],
      })),
    );
  }

  return combinations.map(({ parts, indexes }) => ({
    key: parts.join("|"),
    indexes,
  }));
};

export const buildGrid = ({
  parameters: drafts,
  samples,
}: Pick<SeriesDraft, "parameters" | "samples">): SampleGrid => {
  const read = new Map(
    drafts.map(({ key, values }) => [key, readValues(values)]),
  );
  const parameters = drafts
    .map((parameter, index) => ({
      parameter,
      index,
      values: read.get(parameter.key)?.values ?? [],
    }))
    .filter(({ values }) => values.length > 0);
  const total = parameters.reduce(
    (product, { values }) => product * values.length,
    parameters.length === 0 ? 0 : 1,
  );
  const state = stateOf(read, parameters, total);
  const firstNumber = readFirstNumber(samples.firstNumber) ?? 1;
  let sampleCount = 0;
  const combinations: Combination[] = [];

  for (const combination of state === GridState.Ready
    ? combine(parameters)
    : []) {
    const isLeftOut = samples.leftOut.has(combination.key);
    combinations.push({
      ...combination,
      number: isLeftOut ? null : firstNumber + sampleCount,
    });
    sampleCount += isLeftOut ? 0 : 1;
  }

  return { state, parameters, read, total, combinations, sampleCount };
};

/** Undefined for a series that starts without samples. */
export const toFirstSamples = ({
  parameters,
  samples,
}: Pick<SeriesDraft, "parameters" | "samples">):
  Schema<"FirstSamples"> | undefined => {
  const grid = buildGrid({ parameters, samples });

  return grid.sampleCount === 0
    ? undefined
    : {
        label_pattern: samples.labelPattern.trim(),
        first_number: readFirstNumber(samples.firstNumber) ?? 1,
        parameters: grid.parameters.map(({ index, values }) => ({
          parameter: index,
          values: [...values],
        })),
        left_out: grid.combinations
          .filter(({ number }) => number === null)
          .map(({ indexes }) => [...indexes]),
      };
};
