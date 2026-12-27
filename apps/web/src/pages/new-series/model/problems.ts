import type { Schema } from "@shared/api";

import { NEW_SERIES_STRINGS } from "../config/strings";
import { MAX_TEXT_LENGTH, type SeriesDraft } from "./draft";
import {
  MAX_COMBINATIONS,
  type ValuesDraft,
  ValuesField,
  ValuesMode,
} from "./parameter-values";
import {
  buildGrid,
  GridState,
  hasOneNumberPlace,
  isPatternTooLong,
  readFirstNumber,
} from "./sample-grid";
import { findRepeatedNames, type StepPlanDraft } from "./step-plan";

const { basics, formula, parameters, samples, steps, values } =
  NEW_SERIES_STRINGS;

export enum SeriesField {
  Name = "name",
  Formula = "formula",
  StepPlan = "steps",
  LabelPattern = "samples.label_pattern",
  FirstNumber = "samples.first_number",
}

export enum ParameterField {
  Name = "name",
  Quantity = "quantity",
  Unit = "unit",
}

/** What to correct, by field. */
export type Problems = ReadonlyMap<string, string>;

export const parameterField = (key: string, field: ParameterField) =>
  `parameters.${key}.${field}`;

export const valuesField = (key: string, field: ValuesField) =>
  `parameters.${key}.values.${field}`;

/** Where a problem with all values of a parameter is shown. */
const firstValuesField = (key: string, { mode }: ValuesDraft) =>
  valuesField(
    key,
    mode === ValuesMode.List ? ValuesField.List : ValuesField.From,
  );

export const stepNameField = (key: string) => `steps.${key}.name`;

enum FormulaProblem {
  UnknownElement = "formula_unknown_element",
  UnknownVariable = "formula_unknown_variable",
  CyrillicLetter = "formula_cyrillic_letter",
  Bracket = "formula_bracket",
  Amount = "formula_amount",
  MissingSubstance = "formula_missing_substance",
  DecimalComma = "formula_decimal_comma",
  Character = "formula_character",
}

const FORMULA_TEXTS: Record<FormulaProblem, (rest: string) => string> = {
  [FormulaProblem.UnknownElement]: formula.unknownElement,
  [FormulaProblem.UnknownVariable]: formula.unknownVariable,
  [FormulaProblem.CyrillicLetter]: formula.cyrillicLetter,
  [FormulaProblem.Bracket]: formula.bracket,
  [FormulaProblem.Amount]: formula.amount,
  [FormulaProblem.MissingSubstance]: formula.missingSubstance,
  [FormulaProblem.DecimalComma]: formula.decimalComma,
  [FormulaProblem.Character]: formula.character,
};

const isFormulaProblem = (code: string): code is FormulaProblem =>
  code in FORMULA_TEXTS;

const SHOWN_CHARACTERS = 12;

/** The formula from the wrong place on. The API counts characters, not UTF-16 units. */
const restOf = (text: string, position: number) => {
  const rest = [...text.trim()].slice(position);

  return rest.length > SHOWN_CHARACTERS
    ? `${rest.slice(0, SHOWN_CHARACTERS).join("")}…`
    : rest.join("");
};

const formulaText = (
  { code, position }: Schema<"ErrorDetail">,
  text: string,
) =>
  isFormulaProblem(code) && position !== null
    ? FORMULA_TEXTS[code](restOf(text, position))
    : formula.invalid;

const PARAMETER_TEXTS: Record<ParameterField, string> = {
  [ParameterField.Name]: parameters.nameInvalid,
  [ParameterField.Quantity]: parameters.quantityMissing,
  [ParameterField.Unit]: parameters.unitWrong,
};

const isParameterField = (part: unknown): part is ParameterField =>
  Object.values<unknown>(ParameterField).includes(part);

enum StepProblem {
  RepeatedName = "repeated_step",
}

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
const placeSampleDetail = (
  detail: Schema<"ErrorDetail">,
  [field, index, part]: readonly (string | number)[],
  draft: SeriesDraft,
): [field: string, text: string] | undefined => {
  switch (field) {
    case "label_pattern":
      return [
        SeriesField.LabelPattern,
        labelPatternText(detail, draft.samples.labelPattern),
      ];
    case "first_number":
      return [SeriesField.FirstNumber, samples.firstNumberInvalid];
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

/** Undefined for a detail that belongs to none of the fields. */
const placeDetail = (
  detail: Schema<"ErrorDetail">,
  draft: SeriesDraft,
): [field: string, text: string] | undefined => {
  const [, field, index, part] = detail.location;

  switch (field) {
    case SeriesField.Name:
      return [field, basics.nameInvalid];
    case SeriesField.Formula:
      return [field, formulaText(detail, draft.formula)];
    case "samples":
      return placeSampleDetail(detail, detail.location.slice(2), draft);
    case SeriesField.StepPlan: {
      const step = draft.stepPlan.steps[Number(index)];

      return step !== undefined && part === "name"
        ? [
            stepNameField(step.key),
            detail.code === StepProblem.RepeatedName
              ? steps.nameRepeated
              : steps.nameInvalid,
          ]
        : undefined;
    }
    default: {
      const parameter =
        field === "parameters" ? draft.parameters[Number(index)] : undefined;

      return parameter !== undefined && isParameterField(part)
        ? [parameterField(parameter.key, part), PARAMETER_TEXTS[part]]
        : undefined;
    }
  }
};

/**
 * What the API found wrong in `draft`. Undefined if it cannot be shown next to the fields, or not
 * all of it.
 */
export const readProblems = (
  details: readonly Schema<"ErrorDetail">[],
  draft: SeriesDraft,
): Problems | undefined => {
  const placed = details.map((detail) => placeDetail(detail, draft));

  return placed.length > 0 && placed.every((place) => place !== undefined)
    ? new Map(placed)
    : undefined;
};

const isTooLong = (text: string) => [...text.trim()].length > MAX_TEXT_LENGTH;

const findStepProblems = ({
  source,
  steps: list,
}: StepPlanDraft): [field: string, text: string][] => {
  if (source === "" && list.length === 0) {
    return [[SeriesField.StepPlan, steps.sourceMissing]];
  }

  return [
    ...findRepeatedNames(list).map((key): [string, string] => [
      stepNameField(key),
      steps.nameRepeated,
    ]),
    ...list
      .filter(({ name }) => name.trim() === "" || isTooLong(name))
      .map(({ key, name }): [string, string] => [
        stepNameField(key),
        name.trim() === "" ? steps.nameMissing : steps.nameInvalid,
      ]),
  ];
};

const findSampleProblems = (
  draft: SeriesDraft,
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
        found.push([SeriesField.LabelPattern, samples.labelMissing]);
      } else if (!hasOneNumberPlace(pattern)) {
        found.push([SeriesField.LabelPattern, samples.labelNumber]);
      } else if (isPatternTooLong(pattern)) {
        found.push([SeriesField.LabelPattern, samples.labelInvalid]);
      }

      if (readFirstNumber(draft.samples.firstNumber) === undefined) {
        found.push([SeriesField.FirstNumber, samples.firstNumberInvalid]);
      }

      return found;
    }
  }
};

/** What can be told without the API. It reads the formula, so that there is one reader. */
export const findProblems = (draft: SeriesDraft): Problems => {
  const { name, formula: typedFormula, stepPlan, parameters: list } = draft;
  const problems = new Map<string, string>();

  if (name.trim() === "") {
    problems.set(SeriesField.Name, basics.nameMissing);
  } else if (isTooLong(name)) {
    problems.set(SeriesField.Name, basics.nameInvalid);
  }

  if (isTooLong(typedFormula)) {
    problems.set(SeriesField.Formula, formula.invalid);
  }

  const names = new Set<string>();

  for (const { key, name: typedName, quantity } of list) {
    const parameterName = typedName.trim();
    const nameField = parameterField(key, ParameterField.Name);

    if (parameterName === "") {
      problems.set(nameField, parameters.nameMissing);
    } else if (isTooLong(parameterName)) {
      problems.set(nameField, parameters.nameInvalid);
    } else if (names.has(parameterName)) {
      problems.set(nameField, parameters.nameRepeated);
    }
    names.add(parameterName);

    if (quantity === "") {
      problems.set(
        parameterField(key, ParameterField.Quantity),
        parameters.quantityMissing,
      );
    }
  }

  for (const [field, text] of [
    ...findStepProblems(stepPlan),
    ...findSampleProblems(draft),
  ]) {
    problems.set(field, text);
  }

  return problems;
};
