import { expect, test } from "vitest";

import { PasswordProblem } from "@shared/lib/new-password";
import { NameProblem } from "@shared/lib/person-problems";

import { findProblems } from "./sign-up-problems";

test("nothing is wrong with a form that is filled in", () => {
  expect(
    findProblems(
      {
        name: "Invented Person",
        email: "person@example.com",
        password: "invented phrase",
      },
      "invented phrase",
    ),
  ).toEqual({});
});

test("every empty field is a problem", () => {
  expect(findProblems({ name: "", email: "", password: "" }, "")).toEqual({
    name: NameProblem.Missing,
    email: true,
    password: PasswordProblem.TooShort,
  });
});
