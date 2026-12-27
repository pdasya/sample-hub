import { expect, test } from "vitest";

import { SAMPLE_GRID_STRINGS } from "../config/strings";
import {
  NO_VALUES,
  readValues,
  type ValuesDraft,
  ValuesField,
  ValuesMode,
} from "./parameter-values";
import {
  buildGrid,
  type GridParameter,
  GridState,
  labelOf,
  NO_SAMPLES,
  type SamplesDraft,
  toggleCombination,
  toSampleRequest,
} from "./sample-grid";

const STRINGS = SAMPLE_GRID_STRINGS.values;

const range = (from: string, to = "", step = ""): ValuesDraft => ({
  ...NO_VALUES,
  from,
  to,
  step,
});

const list = (text: string): ValuesDraft => ({
  ...NO_VALUES,
  mode: ValuesMode.List,
  list: text,
});

const byIndex = ({ index }: GridParameter) => ({ parameter: index });

const draftOf = (
  values: readonly ValuesDraft[],
  samples: Partial<SamplesDraft> = {},
) => ({
  parameters: values.map((one, index) => ({
    key: `p${String(index)}`,
    name: `invented ${String(index)}`,
    unit: "1",
    values: one,
  })),
  samples: { ...NO_SAMPLES, labelPattern: "INV-###", ...samples },
});

test.each<[string, ValuesDraft, string[]]>([
  ["nothing typed", range(""), []],
  ["one value", range(" 0.10 "), ["0.10"]],
  ["the same end", range("600", "600"), ["600"]],
  [
    "steps without rounding errors",
    range("0", "0.3", "0.1"),
    ["0.0", "0.1", "0.2", "0.3"],
  ],
  [
    "an end that no step meets",
    range("0", "0.055", "0.02"),
    ["0.00", "0.02", "0.04"],
  ],
  ["values below 0", range("\u22120.1", "0.1", "0.1"), ["-0.1", "0.0", "0.1"]],
  ["a list as typed", list("0, 0.050;1\n+7"), ["0", "0.050", "1", "7"]],
])("reads %s", (_, draft, values) => {
  expect(readValues(draft)).toEqual({ values });
});

test.each<[ValuesDraft, ValuesField, string]>([
  [range("a"), ValuesField.From, STRINGS.notANumber("a")],
  [range("0,1"), ValuesField.From, STRINGS.decimalComma],
  [range("", "1"), ValuesField.From, STRINGS.fromMissing],
  [range("0", "", "1"), ValuesField.To, STRINGS.toMissing],
  [range("2", "1", "1"), ValuesField.To, STRINGS.toTooSmall],
  [range("0", "1"), ValuesField.Step, STRINGS.stepMissing],
  [range("0", "1", "0"), ValuesField.Step, STRINGS.stepTooSmall],
  [range("0", "1000", "1"), ValuesField.Step, STRINGS.tooMany(1000)],
  [list("0,5"), ValuesField.List, STRINGS.listComma],
  [list("0.1 0.10"), ValuesField.List, STRINGS.repeated("0.10")],
])("names what is wrong in %o", (draft, field, text) => {
  expect(readValues(draft)).toEqual({ values: [], problem: { field, text } });
});

test("20 compositions at 5 temperatures give 100 samples", () => {
  const grid = buildGrid(
    draftOf([range("0", "0.095", "0.005"), range("600", "700", "25")]),
  );

  expect([grid.state, grid.sampleCount]).toEqual([GridState.Ready, 100]);
  // The API numbers them in this order too.
  expect(grid.combinations[6]).toMatchObject({ indexes: [1, 1], number: 7 });
});

test("a combination that is left out takes no number and stays out when values are added", () => {
  const [first] = buildGrid(draftOf([list("1 2")])).combinations;
  const samples = { leftOut: new Set([first?.key ?? ""]), firstNumber: "7" };

  const draft = draftOf([list("0 1.0 2"), range("")], samples);

  expect(buildGrid(draft).combinations.map(({ number }) => number)).toEqual([
    7,
    undefined,
    8,
  ]);
  expect(toSampleRequest(draft, byIndex)).toEqual({
    label_pattern: "INV-###",
    first_number: 7,
    parameters: [{ parameter: 0, values: ["0", "1.0", "2"] }],
    left_out: [[1]],
  });
});

test("what is left out stays out when another parameter gets values", () => {
  const draft = draftOf([list("1 2"), range("")]);
  const samples = toggleCombination(draft, "p0=1");
  const wider = draftOf([list("1 2"), list("5 6")], samples);
  const leftOut = (one: typeof draft) =>
    buildGrid(one)
      .combinations.filter(({ isLeftOut }) => isLeftOut)
      .map(({ key }) => key);

  expect(leftOut(wider)).toEqual(["p0=1|p1=5", "p0=1|p1=6"]);

  // One of the two comes back, the other does not.
  const narrower = toggleCombination(wider, "p0=1|p1=5");
  expect(leftOut(draftOf([list("1 2"), list("5 6")], narrower))).toEqual([
    "p0=1|p1=6",
  ]);

  // The value 6 is being typed again, and something else is left out meanwhile.
  const meanwhile = toggleCombination(
    draftOf([list("1 2"), list("5")], narrower),
    "p0=2|p1=5",
  );
  expect(leftOut(draftOf([list("1 2"), list("5 6")], meanwhile))).toEqual([
    "p0=1|p1=6",
    "p0=2|p1=5",
  ]);
});

test("an ID is written with combined letters, as the API stores it", () => {
  expect(labelOf("e\u0301-#", 1)).toBe("\u00E9-1");
});

test("nothing is sent without values or if all combinations are left out", () => {
  const draft = draftOf([list("1")]);
  const leftOut = new Set(buildGrid(draft).combinations.map(({ key }) => key));

  expect(toSampleRequest(draftOf([range("")]), byIndex)).toBeUndefined();
  expect(
    toSampleRequest(draftOf([list("1")], { leftOut }), byIndex),
  ).toBeUndefined();
});

test("too many combinations are counted but not listed", () => {
  const many = range("1", "100", "1");
  const grid = buildGrid(draftOf([many, many]));

  expect(grid).toMatchObject({
    state: GridState.TooMany,
    total: 10_000,
    combinations: [],
  });
});

test("the number is filled up with zeros and can be longer than the pattern", () => {
  expect(labelOf(" A-##-$&", 7)).toBe("A-07-$&");
  expect(labelOf("A-##", 123)).toBe("A-123");
  expect(labelOf("A-#-#", 1)).toBeUndefined();
});
