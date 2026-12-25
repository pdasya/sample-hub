import { expect, test } from "vitest";

import { findProblems, passwordLength, Problem } from "./sign-up-problems";

const VALUES = {
  name: "Invented Person",
  email: "person@example.com",
  password: "invented phrase",
};

test.each([
  ["a password of 15 characters", {}, {}],
  [
    "a password of 14 characters",
    { password: "invented words" },
    { password: Problem.TooShort },
  ],
  [
    "nothing filled in",
    { name: "", email: "", password: "" },
    {
      name: Problem.Missing,
      email: Problem.Invalid,
      password: Problem.TooShort,
    },
  ],
])("finds what is wrong with %s", (_, values, problems) => {
  expect(findProblems({ ...VALUES, ...values })).toEqual(problems);
});

test("a password has as many characters as the API counts", () => {
  // "é" from two characters, and an emoji that JavaScript counts as two.
  expect(passwordLength("e\u0301🔬")).toBe(2);
});
