import { localized } from "@shared/config";

export const NEW_SAMPLES_STRINGS = localized({
  en: {
    path: "Path",
    allSeries: "Series",
    title: "Add samples",
    subtitle: "The samples that the series already has do not change.",
    viewer: {
      title: "You cannot add samples to this series",
      explanation:
        "You can only view this series. Its owner can make you an editor.",
    },
    noParameters: {
      title: "This series has no parameters",
      explanation:
        "Samples are made from the values of the parameters, so none can be added here.",
    },
    back: "Back to the series",
    parameters: {
      title: "Parameters",
      subtitle:
        "Enter the values of the new samples. A parameter without values stays unknown for them.",
    },
    noValues: "Enter values of a parameter, and the new samples appear here.",
    nothingToAdd:
      "There is no sample to add. Enter values, or bring a combination back.",
    cancel: "Cancel",
    submit: "Add samples",
    submitWithCount: (count: number) =>
      count === 1 ? "Add 1 sample" : `Add ${String(count)} samples`,
    submitting: "Adding…",
  },
});
