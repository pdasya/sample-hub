import type { Schema } from "@shared/api";

export const MAX_PARAMETERS = 50;
export const MAX_TEXT_LENGTH = 200;

/** The choice of a series without steps. The API gets null for it. */
export const NO_STEPS = "none";

export interface ParameterDraft {
  /** Stays the same when parameters before it are removed. */
  key: string;
  name: string;
  /** Empty until it is chosen, and the unit with it. */
  quantity: string;
  unit: string;
}

export type ParameterChange = Partial<Omit<ParameterDraft, "key">>;

export interface SeriesDraft {
  name: string;
  formula: string;
  /** The ID of a step template, `NO_STEPS`, or empty until it is chosen. */
  stepPlan: string;
  parameters: readonly ParameterDraft[];
}

/** `corrected` are the fields whose problem no longer has to be shown. */
export type ChangeDraft = (
  part: Partial<SeriesDraft>,
  corrected: readonly string[],
) => void;

export const defaultStepPlan = (
  templates: readonly Schema<"StepTemplateSummary">[],
) =>
  templates.length === 0
    ? NO_STEPS
    : (templates.find(({ is_default }) => is_default)?.id ?? "");

export const toNewSeries = ({
  name,
  formula,
  stepPlan,
  parameters,
}: SeriesDraft): Schema<"NewSeries"> => ({
  name: name.trim(),
  formula: formula.trim() || null,
  parameters: parameters.map((parameter) => ({
    name: parameter.name.trim(),
    quantity: parameter.quantity,
    unit: parameter.unit,
  })),
  step_template_id: stepPlan === NO_STEPS ? null : stepPlan,
});
