import type { Schema } from "@shared/api";

import { NEW_SERIES_STRINGS } from "../config/strings";
import { MAX_TEXT_LENGTH, NO_STEPS, type SeriesDraft } from "./draft";

const { basics, formula, parameters } = NEW_SERIES_STRINGS;

export enum SeriesField {
  Name = "name",
  Formula = "formula",
  StepPlan = "step_template_id",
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
    case SeriesField.StepPlan:
      return [field, basics.stepsDeleted];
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

/** What can be told without the API. It reads the formula, so that there is one reader. */
export const findProblems = (
  { name, formula: typedFormula, stepPlan, parameters: list }: SeriesDraft,
  templates: readonly Schema<"StepTemplateSummary">[],
): Problems => {
  const problems = new Map<string, string>();

  if (name.trim() === "") {
    problems.set(SeriesField.Name, basics.nameMissing);
  } else if (isTooLong(name)) {
    problems.set(SeriesField.Name, basics.nameInvalid);
  }

  if (isTooLong(typedFormula)) {
    problems.set(SeriesField.Formula, formula.invalid);
  }

  if (stepPlan !== NO_STEPS && !templates.some(({ id }) => id === stepPlan)) {
    problems.set(SeriesField.StepPlan, basics.stepsMissing);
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

  return problems;
};
