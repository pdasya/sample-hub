import type { Schema } from "@shared/api";
import { localized } from "@shared/config";

export const SERIES_LIST_STRINGS = localized({
  en: {
    title: "Series",
    subtitle: "Each series is a set of samples with its own plan of steps.",
    newSeries: "New series",
    empty: {
      title: "No series yet",
      explanation:
        "A series holds samples that differ in a few parameters, such as composition or temperature.",
    },
    emptyShared: {
      title: "No series that you can open",
      explanation:
        "There are none yet, or their owners have closed them to others.",
    },
    noFormula: "No common formula",
    owner: "Owner",
    you: "You",
    access: "Access",
    groupAccess: {
      none: "Only the owner and people they chose",
      view: "Everyone in this space can see it",
      edit: "Everyone in this space can see it, and editors can change it",
    } satisfies Record<Schema<"GroupAccess">, string>,
  },
});
