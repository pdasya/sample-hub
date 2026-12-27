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
    noSamples:
      "Enter values of a parameter, and the samples appear here. A series can also start without samples.",
    steps: {
      title: "Steps",
      subtitle:
        "The columns of the series. Their order does not change what is needed before a step.",
      source: "Start with the steps of",
      sourcePlaceholder: "Choose a plan",
      sourceMissing: "Choose a step plan.",
      noSteps: "No steps",
      empty: "The series will have no steps.",
      numbered: (number: number) => `Step ${String(number)}`,
      row: (number: number, name: string) =>
        name === ""
          ? `Step ${String(number)}`
          : `Step ${String(number)}: ${name}`,
      name: "Step",
      nameMissing: "Enter a name, or remove the step.",
      nameInvalid: "Use one line with up to 200 characters.",
      nameRepeated: "Another step has this name.",
      doneOn: "Done on",
      places: {
        synthesis: "Batch",
        sample: "Sample",
        crystal: "Crystal",
        powder: "Powder",
        pellet: "Pellet",
        bar: "Bar",
        disc: "Disc",
      },
      result: "Result",
      results: {
        file: "File",
        number: "Number",
        masses: "Masses",
        check: "Check",
      },
      numberIn: (unit: string) => `Number, ${unit}`,
      requires: "Needed before",
      requiresNothing: "Nothing",
      optional: "Optional",
      optionalExplanation: "Optional steps do not count in the percentage.",
      move: (name: string, number: number, count: number) =>
        `Move ${name}, step ${String(number)} of ${String(count)}`,
      moveUp: "Move up",
      moveDown: "Move down",
      moveToStart: "Move to the start",
      moveToEnd: "Move to the end",
      remove: (name: string) => `Remove ${name}`,
      moved: (name: string, number: number, count: number) =>
        `${name} is now step ${String(number)} of ${String(count)}.`,
      added: (name: string) => `${name} was added at the end.`,
      removed: (name: string) => `${name} was removed.`,
      add: "Add a step",
      full: "A series can have up to 50 steps.",
      replace: {
        title: "Replace the steps?",
        explanation:
          "Your changes to the steps will be lost. The rest of the form stays.",
        confirm: "Replace steps",
        cancel: "Keep my steps",
      },
    },
    cancel: "Cancel",
    submit: "Create series",
    submitWithSamples: (count: number) =>
      count === 1
        ? "Create series with 1 sample"
        : `Create series with ${String(count)} samples`,
    submitting: "Creating…",
  },
});
