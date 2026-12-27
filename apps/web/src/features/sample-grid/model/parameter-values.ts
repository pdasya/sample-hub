import { SAMPLE_GRID_STRINGS } from "../config/strings";
import {
  canonical,
  compare,
  listRange,
  normalizeNumber,
  readDecimal,
} from "./decimal";

const STRINGS = SAMPLE_GRID_STRINGS.values;

/** Of one series at a time, those that are left out included. The API refuses more. */
export const MAX_COMBINATIONS = 1000;

export enum ValuesMode {
  Range = "range",
  List = "list",
}

export enum ValuesField {
  From = "from",
  To = "to",
  Step = "step",
  List = "list",
}

/** As typed. What the other mode has stays, for switching back. */
export interface ValuesDraft extends Record<ValuesField, string> {
  mode: ValuesMode;
}

export const NO_VALUES: ValuesDraft = {
  mode: ValuesMode.Range,
  from: "",
  to: "",
  step: "",
  list: "",
};

/** What is wrong, or not typed yet. */
interface ValuesProblem {
  field: ValuesField;
  text: string;
}

/** `values` are as the API takes them, and empty if there is a problem or nothing is typed. */
export interface ReadValues {
  values: readonly string[];
  problem?: ValuesProblem;
}

const wrong = (field: ValuesField, text: string): ReadValues => ({
  values: [],
  problem: { field, text },
});

const notANumber = (text: string) =>
  text.includes(",") ? STRINGS.decimalComma : STRINGS.notANumber(text.trim());

const readRange = (draft: ValuesDraft): ReadValues => {
  const typed = [ValuesField.From, ValuesField.To, ValuesField.Step].filter(
    (field) => draft[field].trim() !== "",
  );

  if (typed.length === 0) {
    return { values: [] };
  }
  const unreadable = typed.find(
    (field) => readDecimal(draft[field]) === undefined,
  );

  if (unreadable !== undefined) {
    return wrong(unreadable, notANumber(draft[unreadable]));
  }
  const from = readDecimal(draft.from);
  const to = readDecimal(draft.to);
  const step = readDecimal(draft.step);

  if (from === undefined) {
    return wrong(ValuesField.From, STRINGS.fromMissing);
  }

  if (to === undefined) {
    return step === undefined
      ? { values: [normalizeNumber(draft.from)] }
      : wrong(ValuesField.To, STRINGS.toMissing);
  }

  if (compare(to, from) < 0) {
    return wrong(ValuesField.To, STRINGS.toTooSmall);
  }

  if (step === undefined) {
    return compare(to, from) === 0
      ? { values: [normalizeNumber(draft.from)] }
      : wrong(ValuesField.Step, STRINGS.stepMissing);
  }

  if (step.digits <= 0n) {
    return wrong(ValuesField.Step, STRINGS.stepTooSmall);
  }
  const values = listRange(from, to, step, MAX_COMBINATIONS);

  return values === undefined
    ? wrong(ValuesField.Step, STRINGS.tooMany(MAX_COMBINATIONS))
    : { values };
};

const readList = ({ list }: ValuesDraft): ReadValues => {
  const parts = list
    .split(/[\s;]+/)
    .map((part) => part.replace(/^,+|,+$/g, ""))
    .filter((part) => part !== "");
  const seen = new Set<string>();

  for (const part of parts) {
    const value = readDecimal(part);

    if (value === undefined) {
      return wrong(
        ValuesField.List,
        // 0,5 can be one number or two.
        part.includes(",") ? STRINGS.listComma : STRINGS.notANumber(part),
      );
    }

    if (seen.has(canonical(value))) {
      return wrong(ValuesField.List, STRINGS.repeated(part));
    }
    seen.add(canonical(value));
  }

  return parts.length > MAX_COMBINATIONS
    ? wrong(ValuesField.List, STRINGS.tooMany(MAX_COMBINATIONS))
    : { values: parts.map(normalizeNumber) };
};

export const readValues = (draft: ValuesDraft) =>
  draft.mode === ValuesMode.Range ? readRange(draft) : readList(draft);
