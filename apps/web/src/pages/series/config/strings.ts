import type { Schema } from "@shared/api";
import { LANGUAGE, localized } from "@shared/config";

/** Keeps a name with characters that change the direction of writing from garbling the text. */
const isolated = (name: string) => `\u2068${name}\u2069`;

const date = (time: Date) =>
  new Intl.DateTimeFormat(LANGUAGE, { dateStyle: "medium" }).format(time);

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
    access: {
      open: "Access",
      title: "Access to this series",
      manages: "You decide who sees this series and who changes it.",
      asksOwner: (owner: string) =>
        `Only the owner of the series, ${isolated(owner)}, can change this.`,
      close: "Close",
      cancel: "Cancel",
      group: "Everyone in this space",
      groupAccess: {
        none: {
          name: "No access",
          explanation:
            "Closed: only the owner and the people with a role in this series can open it. That goes for owners of the space too.",
        },
        view: {
          name: "Can view",
          explanation:
            "Everyone in this space can see it. Only the owner and the editors of this series can change it.",
        },
        edit: {
          name: "Can edit",
          explanation:
            "Everyone in this space can see it, and everyone who may add data to the space can change it.",
        },
      } satisfies Record<
        Schema<"GroupAccess">,
        { name: string; explanation: string }
      >,
      people: (count: number) => `People in this space (${String(count)})`,
      twoRoles:
        "A role that you give here stays when the series is closed. If someone also has one through the space, the higher one applies.",
      you: "You",
      roleOf: (name: string) => `Role of ${isolated(name)} in this series`,
      noRole: "No role here",
      noAccess: "Cannot open this series",
      /** Where a role comes from. The other source is named if it gives another role. */
      direct: "Given in this series",
      directAndGroup: (groupRole: string) =>
        `Given in this series. ${groupRole} through the space.`,
      throughGroup: "Through the space",
      groupAndDirect: (directRole: string) =>
        `Through the space. ${directRole} in this series.`,
      both: "Given in this series, and through the space",
      ownerAway: (owner: string) =>
        `${isolated(owner)}, the owner of the series, is not in this space at the moment. Until they are back, nobody can change the access.`,
      /** Only if the series is not closed. */
      spaceOwnersEdit:
        "Meanwhile the owners of this space can change the series.",
      outdated: {
        title: "The current access could not be loaded",
        explanation: "What is shown here can be out of date.",
        retry: "Load again",
      },
      narrow: {
        none: {
          title: "Close this series?",
          explanation:
            "Only you and the people with a role in this series can open it then. To let someone keep their access, cancel and give them a role first.",
          submit: "Close the series",
        },
        view: {
          title: "Let the space only view this series?",
          explanation:
            "Only you and the editors of this series can change it then. To let someone go on changing it, cancel and make them an editor first.",
          submit: "Only let them view",
        },
      },
      saving: "Saving…",
      loseAccess: (count: number) => `Can no longer open it (${String(count)})`,
      onlyView: (count: number) => `Can only view it (${String(count)})`,
      nobodyLoses: "Nobody loses access.",
    },
  },
});
