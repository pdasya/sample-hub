import { expect, test } from "vitest";

import {
  findConfirmationProblem,
  findPasswordProblem,
  passwordLength,
  PasswordProblem,
} from "./new-password";

test("a password needs 15 characters", () => {
  expect(findPasswordProblem("invented phrase")).toBeUndefined();
  expect(findPasswordProblem("invented words")).toBe(PasswordProblem.TooShort);
});

test("a password has at most 1024 characters", () => {
  expect(findPasswordProblem("invented".repeat(128))).toBeUndefined();
  expect(findPasswordProblem(`${"invented".repeat(128)}!`)).toBe(
    PasswordProblem.TooLong,
  );
});

test("a password has as many characters as the API counts", () => {
  // "é" from two characters, and an emoji that JavaScript counts as two.
  expect(passwordLength("e\u0301🔬")).toBe(2);
});

test("one password typed on two kinds of devices is not different", () => {
  const password = "caf\u00e9 by the window";

  expect(
    findConfirmationProblem(password, password.normalize("NFD")),
  ).toBeUndefined();
});
