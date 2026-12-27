import {
  type GridParameterDraft,
  NO_SAMPLES,
  NO_VALUES,
  type SamplesDraft,
  toSampleRequest,
  type ValuesDraft,
  ValuesField,
} from "@features/sample-grid";
import type { Schema } from "@shared/api";

/** Only what is typed. The parameters come from the series, also when it is loaded again. */
export interface SamplesFormDraft {
  /** By the ID of the parameter. */
  values: ReadonlyMap<string, ValuesDraft>;
  samples: SamplesDraft;
}

export const EMPTY_DRAFT: SamplesFormDraft = {
  values: new Map(),
  samples: NO_SAMPLES,
};

export const toGridParameters = (
  parameters: readonly Schema<"SeriesParameterSummary">[],
  values: SamplesFormDraft["values"],
): GridParameterDraft[] =>
  parameters.map(({ id, name, unit }) => ({
    key: id,
    name,
    unit,
    values: values.get(id) ?? NO_VALUES,
  }));

export const isDraftTyped = ({ values, samples }: SamplesFormDraft) =>
  samples.labelPattern.trim() !== "" ||
  [...values.values()].some((typed) =>
    Object.values(ValuesField).some((field) => typed[field].trim() !== ""),
  );

/** Undefined if there would be no sample. */
export const toNewSamples = (
  parameters: readonly GridParameterDraft[],
  samples: SamplesDraft,
  version: number,
): Schema<"NewSamples"> | undefined => {
  const request = toSampleRequest({ parameters, samples }, ({ parameter }) => ({
    parameter_id: parameter.key,
  }));

  return request && { ...request, version };
};
