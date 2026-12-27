import { canonical, readDecimal } from "./decimal";
import {
  MAX_COMBINATIONS,
  type ReadValues,
  readValues,
  type ValuesDraft,
} from "./parameter-values";

const MAX_FIRST_NUMBER = 999_999;
/** The API leaves room for a number with more digits than places. */
const MAX_PATTERN_LENGTH = 90;

/** The symbol of the API for a plain number. */
export const NO_UNIT = "1";

export interface GridParameterDraft {
  /** Stays the same when other parameters come or go. */
  key: string;
  name: string;
  /** Empty until it is chosen. */
  unit: string;
  values: ValuesDraft;
}

export interface SamplesDraft {
  /** With `#` for each digit of the number, such as `ABC-###`. */
  labelPattern: string;
  firstNumber: string;
  /**
   * The keys of combinations that get no sample. One stays when a parameter gets its first value, and
   * then stands for all combinations that contain it. Some may no longer be in the grid.
   */
  leftOut: ReadonlySet<string>;
}

export const NO_SAMPLES: SamplesDraft = {
  labelPattern: "",
  firstNumber: "1",
  leftOut: new Set(),
};

/** What the preview is made of. */
export interface GridDraft {
  parameters: readonly GridParameterDraft[];
  samples: SamplesDraft;
}

export interface GridParameter {
  parameter: GridParameterDraft;
  /** Its place among all parameters of the series. */
  index: number;
  values: readonly string[];
}

export interface Combination {
  /** Made of the values, so that it stays left out when others are added. */
  key: string;
  /** For each parameter of the grid, the place of its value. */
  indexes: readonly number[];
  isLeftOut: boolean;
  /** Undefined if it is left out, or while the first number cannot be read. */
  number: number | undefined;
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
    ? // As the API stores it.
      pattern
        .trim()
        .normalize("NFC")
        .replace(/#+/, () => padNumber(pattern, number))
    : undefined;

const keyPart = ({ parameter }: GridParameter, value: string) => {
  const decimal = readDecimal(value);

  return `${parameter.key}=${decimal === undefined ? value : canonical(decimal)}`;
};

const SEPARATOR = "|";

/** `x=0.1` for the parameter x. */
const parameterOf = (part: string) => part.slice(0, part.indexOf("="));

/** Whether a combination contains one that is left out. */
const matchLeftOut = (leftOut: ReadonlySet<string>) => {
  // Mostly one entry: which parameters had values when the combinations were left out.
  const sets = new Map(
    [...leftOut].map((key) => {
      const names = key.split(SEPARATOR).map(parameterOf);

      return [names.join(SEPARATOR), new Set(names)];
    }),
  );

  return (parts: readonly string[]) =>
    [...sets.values()].some((names) =>
      leftOut.has(
        parts.filter((part) => names.has(parameterOf(part))).join(SEPARATOR),
      ),
    );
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

  return combinations;
};

export const buildGrid = ({
  parameters: drafts,
  samples,
}: GridDraft): SampleGrid => {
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
  const firstNumber = readFirstNumber(samples.firstNumber);
  const isIn = matchLeftOut(samples.leftOut);
  let sampleCount = 0;
  const combinations: Combination[] = [];

  for (const { parts, indexes } of state === GridState.Ready
    ? combine(parameters)
    : []) {
    const isLeftOut = isIn(parts);
    combinations.push({
      key: parts.join(SEPARATOR),
      indexes,
      isLeftOut,
      number:
        isLeftOut || firstNumber === undefined
          ? undefined
          : firstNumber + sampleCount,
    });
    sampleCount += isLeftOut ? 0 : 1;
  }

  return { state, parameters, read, total, combinations, sampleCount };
};

/** Leaves the combination out, or brings it back. */
export const toggleCombination = (
  draft: GridDraft,
  key: string,
): SamplesDraft => {
  const { combinations } = buildGrid(draft);
  const { leftOut } = draft.samples;
  const shownKeys = new Set(combinations.map((one) => one.key));
  // Combinations with a value that is being typed again are not in the grid right now.
  const parts = combinations.map((one) => one.key.split(SEPARATOR));
  const isShown = (kept: string) => {
    const wanted = kept.split(SEPARATOR);

    return parts.some((shown) => wanted.every((part) => shown.includes(part)));
  };

  return {
    ...draft.samples,
    leftOut: new Set([
      ...[...leftOut].filter((kept) => !shownKeys.has(kept) && !isShown(kept)),
      ...combinations
        .filter((one) => one.isLeftOut !== (one.key === key))
        .map((one) => one.key),
    ]),
  };
};

/**
 * The samples as the API takes them, undefined if there are none. `placeOf` says which parameter
 * the values belong to.
 */
export const toSampleRequest = <Place extends object>(
  { parameters, samples }: GridDraft,
  placeOf: (parameter: GridParameter) => Place,
) => {
  const grid = buildGrid({ parameters, samples });

  return grid.sampleCount === 0
    ? undefined
    : {
        label_pattern: samples.labelPattern.trim(),
        first_number: readFirstNumber(samples.firstNumber) ?? 1,
        parameters: grid.parameters.map((parameter) => ({
          ...placeOf(parameter),
          values: [...parameter.values],
        })),
        left_out: grid.combinations
          .filter(({ isLeftOut }) => isLeftOut)
          .map(({ indexes }) => [...indexes]),
      };
};
