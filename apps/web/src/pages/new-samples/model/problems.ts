import {
  type GridParameterDraft,
  placeSampleDetail,
  type Problems,
  type SamplesDraft,
} from "@features/sample-grid";
import type { Schema } from "@shared/api";

/**
 * What the API found wrong. Undefined if it cannot be shown next to the fields, or not all of it.
 */
export const readProblems = (
  details: readonly Schema<"ErrorDetail">[],
  parameters: readonly GridParameterDraft[],
  samples: SamplesDraft,
): Problems | undefined => {
  const placed = details.map((detail) =>
    // The place starts with the body, which is the samples themselves.
    placeSampleDetail(detail, detail.location.slice(1), {
      parameters,
      samples,
    }),
  );

  return placed.length > 0 && placed.every((place) => place !== undefined)
    ? new Map(placed)
    : undefined;
};
