import { localized } from "@shared/config";

export const NEW_SERIES_STRINGS = localized({
  en: {
    path: "Path",
    allSeries: "Series",
    title: "New series",
    subtitle: "Describe what the samples have in common and what varies.",
    viewer: {
      title: "You cannot add a series here",
      explanation:
        "You can only view this space. An owner of the space can make you an editor.",
      back: "Back to series",
    },
    basics: {
      title: "Basics",
      access:
        "Everyone in this space will see the series. Only you can change it.",
      name: "Name",
      nameMissing: "Enter a name.",
      nameInvalid: "Use one line with up to 200 characters.",
      formula: "General formula (optional)",
      formulaPlaceholder: "Bi2-xSbxTe3",
      steps: "Step plan",
      stepsPlaceholder: "Choose a plan",
      stepsMissing: "Choose a step plan.",
      stepsDeleted: "This step plan was deleted. Choose another one.",
      noSteps: "No steps",
      noStepsExplanation: "The series will have no steps.",
      stepsOfPlan: (names: readonly string[]) => `Steps: ${names.join(", ")}.`,
    },
    formula: {
      unknownElement: (rest: string) => `There is no such element: “${rest}”.`,
      unknownVariable: (rest: string) =>
        `Put an underscore before this variable, as in Bi_{2-a}: “${rest}”.`,
      cyrillicLetter: (rest: string) =>
        `This starts with a Cyrillic letter. Type it in Latin: “${rest}”.`,
      bracket: (rest: string) => `Check the brackets here: “${rest}”.`,
      amount: (rest: string) => `Check the amount here: “${rest}”.`,
      missingSubstance: (rest: string) =>
        `A substance is missing here: “${rest}”.`,
      decimalComma: (rest: string) =>
        `Write decimals with a point, not a comma: “${rest}”.`,
      character: (rest: string) => `This cannot be read: “${rest}”.`,
      invalid: "Use one line with up to 200 characters.",
    },
    parameters: {
      title: "Parameters",
      subtitle:
        "What differs from sample to sample, such as a composition x or an annealing temperature. All parameters are equal.",
      empty: "No parameters yet.",
      add: "Add parameter",
      full: "A series can have up to 50 parameters.",
      numbered: (number: number) => `Parameter ${String(number)}`,
      remove: (name: string) => `Remove ${name}`,
      removeNumbered: (number: number) => `Remove parameter ${String(number)}`,
      name: "Name",
      nameMissing: "Enter a name, or remove the parameter.",
      nameInvalid: "Use one line with up to 200 characters.",
      nameRepeated: "Another parameter has this name.",
      quantity: "Quantity",
      quantityPlaceholder: "Choose…",
      quantityMissing: "Choose what it measures.",
      unit: "Unit",
      noUnit: "No unit",
      unitWrong: "Choose another unit.",
    },
    cancel: "Cancel",
    submit: "Create series",
    submitting: "Creating…",
  },
});
