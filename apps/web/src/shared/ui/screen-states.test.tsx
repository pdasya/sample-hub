import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
} from "@testing-library/react";
import { MemoryRouter } from "react-router";
import { afterEach, describe, expect, test, vi } from "vitest";

import { ApiError, ApiErrorCode } from "../api";
import { PATHS, SHARED_STRINGS } from "../config";
import {
  EmptyState,
  ErrorState,
  LoadFailedState,
  LoadingState,
  NoAccessState,
} from "./screen-states";

const STRINGS = SHARED_STRINGS.states;

afterEach(() => {
  cleanup();
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

test("loading adds its text to a status that is already there", () => {
  vi.useFakeTimers();
  render(<LoadingState />);
  const status = screen.getByRole("status");

  expect(status.textContent).toBe("");

  act(() => {
    vi.runAllTimers();
  });

  expect(status.textContent).toBe(STRINGS.loading);
});

describe("empty", () => {
  test("it shows what is missing and the action of the screen", () => {
    render(
      <EmptyState
        title="No series yet"
        explanation="A series holds samples."
        action={<button type="button">New series</button>}
      />,
    );

    expect(screen.getByText("No series yet")).toBeTruthy();
    expect(screen.getByText("A series holds samples.")).toBeTruthy();
    expect(screen.getByRole("button", { name: "New series" })).toBeTruthy();
  });

  test("it is not announced as an error", () => {
    render(<EmptyState title="No series yet" />);

    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("error", () => {
  test("it is announced and says what can be done", () => {
    render(<ErrorState />);

    expect(screen.getByRole("alert").textContent).toContain(
      STRINGS.error.explanation,
    );
  });

  test("its button loads the page again if the screen gives no other way", () => {
    const reload = vi.fn();
    vi.stubGlobal("location", { reload });
    render(<ErrorState />);

    fireEvent.click(screen.getByRole("button", { name: STRINGS.error.retry }));

    expect(reload).toHaveBeenCalledOnce();
  });

  test("its button repeats what failed", () => {
    const retry = vi.fn();
    render(<ErrorState onRetry={retry} />);

    fireEvent.click(screen.getByRole("button", { name: STRINGS.error.retry }));

    expect(retry).toHaveBeenCalledExactlyOnceWith();
  });
});

test("no access leaves open whether the record exists, and leads to Home", () => {
  render(
    <MemoryRouter>
      <NoAccessState />
    </MemoryRouter>,
  );

  expect(screen.getByText(STRINGS.noAccess.explanation)).toBeTruthy();
  expect(
    screen
      .getByRole("link", { name: SHARED_STRINGS.goHome })
      .getAttribute("href"),
  ).toBe(PATHS.home);
});

describe("data that did not load", () => {
  const SECRET = "INVENTED-01 has S = 200 µV/K";

  test.each([
    [ApiErrorCode.NotFound, 404, STRINGS.noAccess],
    [ApiErrorCode.NetworkError, 0, STRINGS.lostConnection],
    [ApiErrorCode.InternalError, 500, STRINGS.error],
  ] as const)("%s has a state of its own", (code, status, texts) => {
    render(
      <MemoryRouter>
        <LoadFailedState
          error={new ApiError(status, { code, message: SECRET })}
          onRetry={vi.fn()}
        />
      </MemoryRouter>,
    );

    expect(screen.getByText(texts.title)).toBeTruthy();
    expect(screen.getByText(texts.explanation)).toBeTruthy();
    expect(document.body.textContent).not.toContain(SECRET);
  });

  test("a lost connection can be tried again", () => {
    const retry = vi.fn();
    render(
      <LoadFailedState
        error={
          new ApiError(0, { code: ApiErrorCode.NetworkError, message: "" })
        }
        onRetry={retry}
      />,
    );

    fireEvent.click(screen.getByRole("button", { name: STRINGS.error.retry }));

    expect(retry).toHaveBeenCalledExactlyOnceWith();
  });
});
