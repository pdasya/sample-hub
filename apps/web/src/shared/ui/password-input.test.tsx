import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, expect, test } from "vitest";

import { SHARED_STRINGS } from "../config";
import { Field } from "./field";

afterEach(cleanup);

const LABEL = "Password";
const show = () => {
  render(
    <form
      aria-label="Invented form"
      onSubmit={(event) => {
        event.preventDefault();
      }}
    >
      <Field label={LABEL} error={undefined} type="password" />
    </form>,
  );
  const input = screen.getByLabelText<HTMLInputElement>(LABEL);
  fireEvent.change(input, { target: { value: "an invented phrase" } });

  return input;
};
const click = (name: string) => {
  fireEvent.click(screen.getByRole("button", { name }));
};

test("a password is shown and hidden again, and stays typed", () => {
  const input = show();
  expect(input.type).toBe("password");

  click(SHARED_STRINGS.showPassword);
  expect([input.type, input.value]).toEqual(["text", "an invented phrase"]);
  expect(input.getAttribute("spellcheck")).toBe("false");

  click(SHARED_STRINGS.hidePassword);
  expect([input.type, input.value]).toEqual(["password", "an invented phrase"]);
});

test("a shown password is hidden when the form is sent", () => {
  const input = show();
  click(SHARED_STRINGS.showPassword);

  fireEvent.submit(screen.getByRole("form"));

  expect(input.type).toBe("password");
});
