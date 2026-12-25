import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import type { ReactNode } from "react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { SHARED_STRINGS } from "@/shared/config";

import { APP_STRINGS } from "../config/strings";
import { router } from "./router";

const SECRET = "INVENTED-01 has S = 200 µV/K";
const failing = vi.hoisted(() => ({ layout: false }));

vi.mock("@/pages/not-built", () => ({
  NotBuiltPage: ({ title }: { title: string }) => {
    if (title === APP_STRINGS.screens.home) {
      throw new Error(SECRET);
    }

    return <h1>{title}</h1>;
  },
}));

vi.mock("./signed-in-only", () => ({
  SignedInOnly: ({ children }: { children: ReactNode }) => children,
}));

vi.mock("../layout/signed-in-person", () => ({ SignedInPerson: () => null }));

vi.mock("../layout/home-link", () => ({
  HomeLink: () => {
    if (failing.layout) {
      throw new Error(SECRET);
    }

    return null;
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
  failing.layout = false;
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const expectErrorWithoutMessage = async () => {
  expect((await screen.findByRole("alert")).textContent).toContain(
    SHARED_STRINGS.states.error.explanation,
  );
  expect(document.body.textContent).not.toContain(SECRET);
};

test("a failure of the navigation shows the error state without the message", async () => {
  failing.layout = true;
  render(<RouterProvider router={router} />);

  await expectErrorWithoutMessage();
  expect(screen.queryByRole("navigation")).toBeNull();
});

test("a screen that fails shows the error state without the message, and the navigation leads out", async () => {
  render(<RouterProvider router={router} />);

  await expectErrorWithoutMessage();

  fireEvent.click(
    screen.getByRole("link", { name: APP_STRINGS.screens.series }),
  );

  expect(
    await screen.findByRole("heading", { name: APP_STRINGS.screens.series }),
  ).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});
