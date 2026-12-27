import type { Schema } from "@shared/api";

import { type StepPlanDraft, toNewSteps } from "./step-plan";

export const MAX_PARAMETERS = 50;
export const MAX_TEXT_LENGTH = 200;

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
  stepPlan: StepPlanDraft;
  parameters: readonly ParameterDraft[];
}

/** `corrected` are the fields whose problem no longer has to be shown. */
export type ChangeDraft = (
  part: Partial<SeriesDraft>,
  corrected: readonly string[],
) => void;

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
  steps: toNewSteps(stepPlan),
});
