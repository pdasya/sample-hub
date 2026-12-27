import { localized } from "@shared/config";

export const SAMPLE_GRID_STRINGS = localized({
  en: {
    /** Until it has a name. */
    parameter: (number: number) => `Parameter ${String(number)}`,
    /** The values that the samples get for one parameter. */
    values: {
      mode: "Values for the samples",
      modes: { range: "Range", list: "List" },
      from: "From",
      to: "To",
      step: "Step",
      list: "Values",
      listPlaceholder: "0, 0.01, 0.05",
      count: (count: number) =>
        count === 1 ? "1 value" : `${String(count)} values`,
      notANumber: (text: string) => `This is not a number: “${text}”.`,
      decimalComma: "Write decimals with a point, not a comma.",
      listComma: "Write decimals with a point, and put a space after a comma.",
      fromMissing: "Enter the first value.",
      toMissing: "Enter the last value, or remove the step.",
      toTooSmall: "This is less than the first value.",
      stepMissing: "Enter the step.",
      stepTooSmall: "The step must be more than 0.",
      repeated: (value: string) => `${value} is there twice.`,
      tooMany: (limit: number) =>
        `These are more than ${String(limit)} values.`,
      outOfRange: "A value is too large or too small to calculate with.",
    },
    samples: {
      title: "Samples",
      subtitle:
        "One sample for each combination of the values. Click a cell to leave a combination out or bring it back.",
      unfinished: (name: string, problem: string) => `${name}: ${problem}`,
      tooMany: (count: number, limit: number) =>
        `The values give ${String(count)} samples together. At most ${String(limit)} can be created at once.`,
      labelPattern: "Sample IDs",
      labelHelp:
        "Each # is a digit of the number: ABC-### gives ABC-001, ABC-002 and so on.",
      labelPlaceholder: "ABC-###",
      labelMissing: "Enter the IDs, such as ABC-###.",
      labelNumber: "Mark the place of the number once, as in ABC-###.",
      labelCharacter: (rest: string) =>
        `This space, dash or invisible character cannot be in an ID: “${rest}”.`,
      labelInvalid: "Use one line with up to 90 characters.",
      firstNumber: "First number",
      firstNumberInvalid: "Enter a whole number from 0 to 999999.",
      taken: (labels: readonly string[], more: number) =>
        `Other samples in this space have ${labels.join(", ")}${more > 0 ? ` and ${String(more)} more of these IDs` : ""}. Change the IDs or the first number.`,
      unchecked:
        "It could not be checked whether these IDs are free. If one is taken, nothing is saved and you see which.",
      count: (count: number) =>
        count === 1 ? "1 sample" : `${String(count)} samples`,
      labels: (first: string, last: string) =>
        first === last ? first : `${first} to ${last}`,
      takenCount: (count: number) =>
        count === 1 ? "1 ID taken" : `${String(count)} IDs taken`,
      leftOut: (count: number) => `${String(count)} left out`,
      unknown: (names: readonly string[]) =>
        `Without values, and so not known for these samples: ${names.join(", ")}.`,
      value: (name: string, value: string) => `${name} = ${value}`,
      cell: (combination: string, label: string) => `${combination}: ${label}`,
      cellTaken: (combination: string, label: string) =>
        `${combination}: ${label}, taken by another sample`,
    },
  },
});
