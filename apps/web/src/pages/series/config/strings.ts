import type { Schema } from "@shared/api";
import { localized } from "@shared/config";

export const SERIES_STRINGS = localized({
  en: {
    /** Until the name of the series is known. */
    title: "Series",
    breadcrumb: "Breadcrumb",
    allSeries: "Series",
    sampleCount: (count: number) =>
      count === 1 ? "1 sample" : `${String(count)} samples`,
    droppedCount: (count: number) => `${String(count)} dropped`,
    percentDone: (percent: number) =>
      `${String(percent)} % of planned steps done`,
    noSamples: {
      title: "No samples yet",
      explanation:
        "The progress of each sample appears here once the series has samples.",
    },
    noSteps: "This series has no steps, so there is no progress to show.",
    matrix: "Progress of each sample",
    sample: "Sample",
    dropped: "Dropped",
    unknownValue: "Not known",
    optional: "Optional",
    percent: (percent: number) => `${String(percent)} %`,
    /** After the percentage of a step, for screen readers. */
    done: "done",
    noPercent: "No sample needs this step",
    statuses: {
      done: "Done",
      in_progress: "In progress",
      to_do: "To do",
      redo: "Redo",
      skipped: "Skipped",
    } satisfies Record<Schema<"CellStatus">, string>,
  },
});
