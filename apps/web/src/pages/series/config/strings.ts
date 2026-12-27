import type { Schema } from "@shared/api";
import { LANGUAGE, localized } from "@shared/config";

const date = (time: Date) =>
  new Intl.DateTimeFormat(LANGUAGE, { dateStyle: "medium" }).format(time);

export const SERIES_STRINGS = localized({
  en: {
    /** Until the name of the series is known. */
    title: "Series",
    breadcrumb: "Breadcrumb",
    allSeries: "Series",
    addSamples: "Add samples",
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
    cell: {
      open: (sample: string, step: string, status: string) =>
        `${sample}, ${step}: ${status}`,
      close: "Close the panel",
      performedBy: "Operator",
      confirmedBy: "Confirmed by",
      unknownPerson: "Not known",
      unknownDate: "Date not known",
      date,
      startedOn: (time: Date) => `Started ${date(time)}`,
      main: "Main attempt",
      decidesStatus: "Gives the cell its status",
      cutFrom: "Cut from",
      replaced: "Replaced",
      history: (count: number) => `History (${String(count)})`,
      historyExplanation:
        "No longer valid, because an earlier step was repeated. Does not count in the status.",
      waitsFor: (steps: string[]) => `Waits for: ${steps.join(", ")}`,
      canBeDone: "Can be done now.",
      skippedExplanation: "This sample does not need this step.",
      synthesis: (sampleCount: number) =>
        sampleCount === 1
          ? "Done on the whole batch"
          : `Done once for the ${String(sampleCount)} samples of the batch`,
      noAttempts: "Nothing is recorded yet.",
      noPieces: {
        crystal: "This sample has no crystals yet.",
        powder: "This sample has no powder yet.",
        pellet: "This sample has no pellets yet.",
        bar: "This sample has no bars yet.",
        disc: "This sample has no discs yet.",
      } satisfies Record<
        Exclude<Schema<"DoneOn">, "sample" | "synthesis">,
        string
      >,
    },
  },
});
