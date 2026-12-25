import { cleanup, render, screen } from "@testing-library/react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { SHARED_STRINGS } from "@/shared/config";

import { APP_STRINGS } from "../config/strings";
import { router } from "./router";

const SECRET = "INVENTED-01 has S = 200 µV/K";

vi.mock("@/pages/not-built", () => ({
  NotBuiltPage: () => {
    throw new Error(SECRET);
  },
}));

beforeEach(() => {
  // jsdom has neither, and React and the router report the error of the test.
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
  vi.spyOn(console, "error").mockImplementation(() => undefined);
});

afterEach(() => {
  cleanup();
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

test("a screen that fails shows the error state without the message, and keeps the navigation", async () => {
  render(<RouterProvider router={router} />);

  expect((await screen.findByRole("alert")).textContent).toContain(
    SHARED_STRINGS.states.error.explanation,
  );
  expect(document.body.textContent).not.toContain(SECRET);
  expect(
    screen.getByRole("navigation", { name: APP_STRINGS.workspace }),
  ).toBeTruthy();
});
