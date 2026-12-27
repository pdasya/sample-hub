import {
  type GridParameterDraft,
  type SamplesDraft,
  toSampleRequest,
} from "@features/sample-grid";
import type { Schema } from "@shared/api";

import { type StepPlanDraft, toNewSteps } from "./step-plan";

export const MAX_PARAMETERS = 50;
export const MAX_TEXT_LENGTH = 200;

/** The values are for the samples that are created with the series. */
export interface ParameterDraft extends GridParameterDraft {
  /** Empty until it is chosen, and the unit with it. */
  quantity: string;
}

export type ParameterChange = Partial<Omit<ParameterDraft, "key">>;

export interface SeriesDraft {
  name: string;
  formula: string;
  stepPlan: StepPlanDraft;
  parameters: readonly ParameterDraft[];
  samples: SamplesDraft;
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
  samples,
}: SeriesDraft): Schema<"NewSeries"> => {
  const firstSamples = toSampleRequest(
    { parameters, samples },
    ({ index }) => ({ parameter: index }),
  );

  return {
    name: name.trim(),
    formula: formula.trim() || null,
    parameters: parameters.map((parameter) => ({
      name: parameter.name.trim(),
      quantity: parameter.quantity,
      unit: parameter.unit,
    })),
    steps: toNewSteps(stepPlan),
    ...(firstSamples && { samples: firstSamples }),
  };
};
