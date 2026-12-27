import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, describe, expect, test, vi } from "vitest";

import { PASSWORD_RESET_STRINGS } from "@pages/password-reset/config/strings";
import { SIGN_IN_STRINGS } from "@pages/sign-in/config/strings";
import { ApiErrorCode, createQueryClient, type Schema } from "@shared/api";
import { PATHS, SHARED_STRINGS, workspacePaths } from "@shared/config";

import { APP_STRINGS } from "../config/strings";
import { router } from "./router";

// Node's Request, unlike the browser's, does not know the address of the page. The API client takes
// it over when it is created, so this comes before the imports.
vi.hoisted(() => {
  const NodeRequest = globalThis.Request;
  globalThis.Request = new Proxy(NodeRequest, {
    construct: (_, [url, init]: [string, RequestInit?]) =>
      new NodeRequest(new URL(url, "http://hub.test"), init),
  });
});

const CHANGE = PASSWORD_RESET_STRINGS.change;
const FAILED = PASSWORD_RESET_STRINGS.failed;
const CODE_STRINGS = SHARED_STRINGS.emailCode;
const PASSWORD_STRINGS = SHARED_STRINGS.newPassword;
const EMAIL = "person@example.com";
const PASSWORD = "an invented phrase";
const CODE = "482913";
const PERSONAL: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000b1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_edit: true,
  can_manage: false,
};
const START_PATH = "/api/password-resets";
const changePath = (number: number) =>
  `/api/password-resets/00000000-0000-0000-0000-00000000000${String(number)}/password`;

const refusal = (
  status: number,
  code: ApiErrorCode,
  details: Schema<"ErrorDetail">[] = [],
) => Response.json({ code, message: "for developers", details }, { status });

/** Stands in for the API. Resets get the ids 1, 2, … `refuse` replaces the next answers. */
const server = {
  isSignedIn: false,
  isReachable: true,
  resets: 0,
  refuse: undefined as (() => Response) | undefined,
  received: [] as { path: string; body: unknown }[],
};

const answer = async (request: Request): Promise<Response> => {
  if (!server.isReachable) {
    throw new TypeError("Failed to fetch");
  }
  const account = {
    id: "00000000-0000-0000-0000-0000000000a1",
    name: "Invented Person",
    email: EMAIL,
  };

  const path = new URL(request.url).pathname;

  if (request.method === "GET") {
    if (!server.isSignedIn) {
      return refusal(401, ApiErrorCode.NotSignedIn);
    }

    return Response.json(path === "/api/workspaces" ? [PERSONAL] : account);
  }
  server.received.push({ path, body: await request.json() });

  if (server.refuse !== undefined) {
    return server.refuse();
  }

  if (path === START_PATH) {
    server.resets += 1;
    const id = `00000000-0000-0000-0000-00000000000${String(server.resets)}`;

    return Response.json({ id }, { status: 202 });
  }
  server.isSignedIn = true;

  return Response.json(account);
};

beforeEach(() => {
  Object.assign(server, {
    isSignedIn: false,
    isReachable: true,
    resets: 0,
    refuse: undefined,
    received: [],
  });
  vi.stubGlobal("fetch", answer);
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const show = () =>
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );

const field = (label: string) =>
  screen.findByLabelText<HTMLInputElement>(label);
const emailField = () => field(PASSWORD_RESET_STRINGS.email);
const codeField = () => field(CODE_STRINGS.label);
const passwordField = () => field(CHANGE.password);
const confirmationField = () => field(PASSWORD_STRINGS.confirm);
const click = (name: string) => {
  fireEvent.click(screen.getByRole("button", { name }));
};
const type = (input: HTMLInputElement, value: string) => {
  fireEvent.change(input, { target: { value } });
};

const openRequest = async () => {
  await router.navigate(PATHS.resetPassword);
  show();
  await emailField();
};

const sendEmail = async (email = EMAIL) => {
  type(await emailField(), email);
  click(PASSWORD_RESET_STRINGS.submit);
};

const openChange = async () => {
  await openRequest();
  await sendEmail();
  await codeField();
};

const save = async (
  code = CODE,
  password = PASSWORD,
  confirmation = password,
) => {
  type(await codeField(), code);
  type(await passwordField(), password);
  type(await confirmationField(), confirmation);
  click(CHANGE.submit);
};

const findAlert = async (text: string) => {
  await waitFor(() => {
    expect(
      screen.getAllByRole("alert").map(({ textContent }) => textContent),
    ).toContainEqual(expect.stringContaining(text));
  });
};

test("a forgotten password is replaced, from the sign-in screen to Home", async () => {
  await router.navigate(PATHS.signIn);
  show();
  fireEvent.click(
    await screen.findByRole("link", { name: SIGN_IN_STRINGS.forgotPassword }),
  );
  const email = await emailField();
  await waitFor(() => {
    expect(document.activeElement).toBe(email);
  });
  await sendEmail(` ${EMAIL} `);

  const code = await codeField();
  await waitFor(() => {
    expect(document.activeElement).toBe(code);
  });
  expect(screen.getByText(EMAIL)).toBeTruthy();
  await save();

  expect(
    await screen.findByRole("heading", { name: APP_STRINGS.screens.home }),
  ).toBeTruthy();
  expect(server.received).toEqual([
    { path: START_PATH, body: { email: EMAIL } },
    { path: changePath(1), body: { code: CODE, password: PASSWORD } },
  ]);
});

test("a signed-in person gets to Home instead", async () => {
  server.isSignedIn = true;
  await router.navigate(PATHS.resetPassword);
  show();
  expect(screen.queryByRole("heading")).toBeNull();

  await waitFor(() => {
    expect(router.state.location.pathname).toBe(
      workspacePaths(PERSONAL.id).home,
    );
  });
});

describe("the request", () => {
  test("is not sent with a wrong address", async () => {
    await openRequest();
    await sendEmail("person");

    expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
    const focused = await emailField();
    expect(document.activeElement).toBe(focused);
    expect(server.received).toEqual([]);
  });

  test("shows an address that the API refuses next to the field", async () => {
    server.refuse = () =>
      refusal(422, ApiErrorCode.ValidationError, [
        {
          location: ["body", "email"],
          code: "string_pattern",
          message: "",
          position: null,
          label: null,
        },
      ]);
    await openRequest();
    await sendEmail();

    expect(await screen.findByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
  });

  test("explains that no code works for now", async () => {
    server.refuse = () => refusal(429, ApiErrorCode.TooManyCodes);
    await openRequest();
    await sendEmail();

    await findAlert(FAILED.tooManyCodes.explanation);
  });

  test("explains too many emails and a lost connection", async () => {
    server.refuse = () => refusal(429, ApiErrorCode.TooManyAttempts);
    await openRequest();
    await sendEmail();
    await findAlert(SHARED_STRINGS.tooManyEmails.title);

    server.isReachable = false;
    await sendEmail();
    await findAlert(SHARED_STRINGS.states.lostConnection.title);
  });
});

describe("the new password", () => {
  test("is recognised by password managers, with its address", async () => {
    await openChange();
    const password = await passwordField();
    const username = password.form?.elements.namedItem("email");

    expect([password.type, password.autocomplete]).toEqual([
      "password",
      "new-password",
    ]);
    expect(username).toMatchObject({ value: EMAIL, autocomplete: "username" });
  });

  test("is not sent when it is too short or the code is incomplete", async () => {
    await openChange();
    await save("4829", "short");

    await findAlert(CODE_STRINGS.incomplete);
    expect(screen.getByText(PASSWORD_STRINGS.tooShort(5))).toBeTruthy();
    const focused = await codeField();
    expect(document.activeElement).toBe(focused);
    expect(server.received).toHaveLength(1);
  });

  test("is checked while it is typed", async () => {
    await openChange();
    const password = await passwordField();
    expect(password.getAttribute("aria-describedby")).toBeNull();

    type(password, "short");
    expect(screen.getByText(PASSWORD_STRINGS.tooShort(5))).toBeTruthy();

    type(password, PASSWORD);
    expect(password.getAttribute("aria-describedby")).toBeNull();
  });

  test("is not sent when the two differ", async () => {
    await openChange();
    await save(CODE, PASSWORD, "another phrase");

    expect(screen.getByText(PASSWORD_STRINGS.confirmDifferent)).toBeTruthy();
    const confirmation = await confirmationField();
    expect(document.activeElement).toBe(confirmation);
    expect(server.received).toHaveLength(1);

    type(await passwordField(), "another phrase");
    expect(screen.queryByText(PASSWORD_STRINGS.confirmDifferent)).toBeNull();
  });

  test.each([
    ["weak_password", PASSWORD_STRINGS.tooEasy],
    ["known_password", PASSWORD_STRINGS.wellKnown],
  ])("with %s is explained, and the code stays", async (code, text) => {
    await openChange();
    server.refuse = () =>
      refusal(422, ApiErrorCode.ValidationError, [
        {
          location: ["body", "password"],
          code,
          message: "",
          position: null,
          label: null,
        },
      ]);
    await save();

    expect(await screen.findByText(text)).toBeTruthy();
    const focused = await passwordField();
    expect(document.activeElement).toBe(focused);
    expect((await codeField()).value).toBe(CODE);
  });

  test.each([
    [ApiErrorCode.WrongCode, 400, CODE_STRINGS.wrong],
    [ApiErrorCode.CodeExpired, 410, CODE_STRINGS.expired],
  ])("stays typed after %s", async (reason, status, text) => {
    await openChange();
    server.refuse = () => refusal(status, reason);
    await save();

    await findAlert(text);
    const code = await codeField();
    expect(document.activeElement).toBe(code);
    expect([code.selectionStart, code.selectionEnd]).toEqual([0, 6]);
    expect((await passwordField()).value).toBe(PASSWORD);
  });

  test("explains another failure", async () => {
    await openChange();
    server.refuse = () => refusal(500, ApiErrorCode.InternalError);
    await save();

    await findAlert(FAILED.other.title);
  });

  test.each([CHANGE.submit, CODE_STRINGS.sendNew])(
    "is no longer asked for when no code works, after pressing %s",
    async (button) => {
      await openChange();
      server.refuse = () => refusal(429, ApiErrorCode.TooManyCodes);
      type(await codeField(), CODE);
      type(await passwordField(), PASSWORD);
      type(await confirmationField(), PASSWORD);
      click(button);

      await findAlert(FAILED.tooManyCodes.title);
      const other = screen.getByRole("button");
      expect(other.textContent).toBe(FAILED.tooManyCodes.action);
      expect(document.activeElement).toBe(other);

      fireEvent.click(other);
      expect((await emailField()).value).toBe(EMAIL);
    },
  );
});

test("a lost answer says that the password may already be changed", async () => {
  await openChange();
  server.isReachable = false;
  await save();

  await findAlert(FAILED.lostConnection.explanation);
});

describe("a new code", () => {
  test("replaces the old one and leaves the typed password", async () => {
    await openChange();
    type(await codeField(), "1");
    type(await passwordField(), PASSWORD);
    type(await confirmationField(), PASSWORD);
    click(CODE_STRINGS.sendNew);

    expect(await screen.findByText(CHANGE.newCodeSent)).toBeTruthy();
    const code = await codeField();
    expect(code.value).toBe("");
    expect(document.activeElement).toBe(code);
    expect((await passwordField()).value).toBe(PASSWORD);
    expect((await confirmationField()).value).toBe(PASSWORD);

    await save();
    await waitFor(() => {
      expect(server.received.at(-1)?.path).toBe(changePath(2));
    });
  });

  test("is refused after too many emails, and it says why", async () => {
    await openChange();
    server.refuse = () => refusal(429, ApiErrorCode.TooManyAttempts);
    click(CODE_STRINGS.sendNew);

    await findAlert(SHARED_STRINGS.tooManyEmails.title);
  });

  test("can go to another address", async () => {
    await openChange();
    click(CODE_STRINGS.changeEmail);

    expect((await emailField()).value).toBe(EMAIL);
    await sendEmail("another@example.com");

    expect(await screen.findByText("another@example.com")).toBeTruthy();
  });

  test("is still asked for after the page was loaded again", async () => {
    await openChange();
    type(await passwordField(), PASSWORD);
    const { state } = router.state.location as { state: unknown };
    expect(JSON.stringify(state)).not.toContain(PASSWORD);

    cleanup();
    await act(() => router.navigate(PATHS.resetPassword, { state }));
    show();

    expect(await codeField()).toBeTruthy();
    expect(screen.getByText(EMAIL)).toBeTruthy();
  });
});
