import type { Schema } from "@shared/api";
import { restOf } from "@shared/lib/rest-of-text";

import { SAMPLE_GRID_STRINGS } from "../config/strings";
import {
  MAX_COMBINATIONS,
  type ValuesDraft,
  ValuesField,
  ValuesMode,
} from "./parameter-values";
import {
  buildGrid,
  type GridDraft,
  GridState,
  hasOneNumberPlace,
  isPatternTooLong,
  readFirstNumber,
} from "./sample-grid";

const { samples, values } = SAMPLE_GRID_STRINGS;

/** What to correct, by field. */
export type Problems = ReadonlyMap<string, string>;

export enum SampleField {
  LabelPattern = "samples.label_pattern",
  FirstNumber = "samples.first_number",
}

export const valuesField = (key: string, field: ValuesField) =>
  `parameters.${key}.values.${field}`;

/** Where a problem with all values of a parameter is shown. */
const firstValuesField = (key: string, { mode }: ValuesDraft) =>
  valuesField(
    key,
    mode === ValuesMode.List ? ValuesField.List : ValuesField.From,
  );

enum SampleProblem {
  LabelCharacter = "label_character",
  LabelNumber = "label_number",
}

const labelPatternText = (
  { code, position }: Schema<"ErrorDetail">,
  pattern: string,
) => {
  if (code === SampleProblem.LabelCharacter && position !== null) {
    return samples.labelCharacter(restOf(pattern, position));
  }

  return code === SampleProblem.LabelNumber
    ? samples.labelNumber
    : samples.labelInvalid;
};

/** `place` leads to the wrong part inside the samples of the request. */
export const placeSampleDetail = (
  detail: Schema<"ErrorDetail">,
  [field, index, part]: readonly (string | number)[],
  draft: GridDraft,
): [field: string, text: string] | undefined => {
  switch (field) {
    case "label_pattern":
      return [
        SampleField.LabelPattern,
        labelPatternText(detail, draft.samples.labelPattern),
      ];
    case "first_number":
      return [SampleField.FirstNumber, samples.firstNumberInvalid];
    default: {
      const place =
        field === "parameters" && part === "values"
          ? buildGrid(draft).parameters[Number(index)]
          : undefined;

      return (
        place && [
          firstValuesField(place.parameter.key, place.parameter.values),
          values.outOfRange,
        ]
      );
    }
  }
};

/** What can be told without the API. */
export const findSampleProblems = (
  draft: GridDraft,
): [field: string, text: string][] => {
  const grid = buildGrid(draft);

  switch (grid.state) {
    case GridState.Empty:
      return [];
    case GridState.Unfinished:
      return [...grid.read].flatMap(([key, { problem }]) =>
        problem === undefined
          ? []
          : [[valuesField(key, problem.field), problem.text]],
      );
    case GridState.TooMany:
      return grid.parameters
        .slice(-1)
        .map(({ parameter }) => [
          firstValuesField(parameter.key, parameter.values),
          samples.tooMany(grid.total, MAX_COMBINATIONS),
        ]);
    case GridState.Ready: {
      const pattern = draft.samples.labelPattern;
      const found: [field: string, text: string][] = [];

      if (grid.sampleCount === 0) {
        return found;
      }

      if (pattern.trim() === "") {
        found.push([SampleField.LabelPattern, samples.labelMissing]);
      } else if (!hasOneNumberPlace(pattern)) {
        found.push([SampleField.LabelPattern, samples.labelNumber]);
      } else if (isPatternTooLong(pattern)) {
        found.push([SampleField.LabelPattern, samples.labelInvalid]);
      }

      if (readFirstNumber(draft.samples.firstNumber) === undefined) {
        found.push([SampleField.FirstNumber, samples.firstNumberInvalid]);
      }

      return found;
    }
  }
};
