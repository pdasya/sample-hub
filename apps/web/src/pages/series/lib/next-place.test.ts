import { expect, test } from "vitest";

import { nextPlace, type Place } from "./next-place";

const SIZE = { rows: 20, columns: 4, page: 6 };

const press = (key: string, from: Place, ctrlKey = false) =>
  nextPlace({ key, ctrlKey }, from, SIZE);

test.each([
  ["ArrowUp", { row: 4, column: 2 }],
  ["ArrowDown", { row: 6, column: 2 }],
  ["ArrowLeft", { row: 5, column: 1 }],
  ["ArrowRight", { row: 5, column: 3 }],
  ["Home", { row: 5, column: 0 }],
  ["End", { row: 5, column: 3 }],
  ["PageUp", { row: 0, column: 2 }],
  ["PageDown", { row: 11, column: 2 }],
])("%s leads to the right cell", (key, expected) => {
  expect(press(key, { row: 5, column: 2 })).toEqual(expected);
});

test("with Ctrl, Home and End lead to the corners", () => {
  const from = { row: 5, column: 2 };

  expect(press("Home", from, true)).toEqual({ row: 0, column: 0 });
  expect(press("End", from, true)).toEqual({ row: 19, column: 3 });
});

test("PageDown stops at the last row", () => {
  expect(press("PageDown", { row: 17, column: 0 })).toEqual({
    row: 19,
    column: 0,
  });
});

test("the browser keeps an arrow at the edge and every other key", () => {
  const first = { row: 0, column: 0 };
  const last = { row: 19, column: 3 };

  expect(press("ArrowUp", first)).toBeNull();
  expect(press("ArrowLeft", first)).toBeNull();
  expect(press("ArrowDown", last)).toBeNull();
  expect(press("ArrowRight", last)).toBeNull();
  expect(press("Enter", first)).toBeNull();
  expect(press("ArrowDown", first, true)).toBeNull();
});
