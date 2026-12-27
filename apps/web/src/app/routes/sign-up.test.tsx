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

import { SIGN_UP_STRINGS } from "@pages/sign-up/config/strings";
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

const FAILED = SIGN_UP_STRINGS.failed;
const CODE_STRINGS = SHARED_STRINGS.emailCode;
const PASSWORD_STRINGS = SHARED_STRINGS.newPassword;
const VALUES: Schema<"SignUpRequest"> = {
  name: "Invented Person",
  email: "person@example.com",
  password: "an invented phrase",
};
const PERSONAL: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_edit: true,
  can_manage: false,
};
const SIGN_UP_ID = "00000000-0000-0000-0000-000000000009";
const SIGN_UP_PATH = "/api/sign-ups";
const CONFIRMATION_PATH = `/api/sign-ups/${SIGN_UP_ID}/confirmation`;
const NEW_CODE_PATH = `/api/sign-ups/${SIGN_UP_ID}/code`;
const CODE = "482913";

const refusal = (
  status: number,
  code: ApiErrorCode,
  details: Schema<"ErrorDetail">[] = [],
) => Response.json({ code, message: "for developers", details }, { status });

/** Stands in for the API. `refusals` holds the answer of a path that refuses. */
const server = {
  isSignedIn: false,
  isReachable: true,
  refusals: new Map<string, () => Response>(),
  received: [] as { path: string; body: unknown }[],
};

const answer = async (request: Request): Promise<Response> => {
  if (!server.isReachable) {
    throw new TypeError("Failed to fetch");
  }
  const path = new URL(request.url).pathname;
  const account = {
    id: "00000000-0000-0000-0000-000000000001",
    name: VALUES.name,
    email: VALUES.email,
  };

  if (request.method === "GET") {
    if (!server.isSignedIn) {
      return refusal(401, ApiErrorCode.NotSignedIn);
    }

    return Response.json(path === "/api/workspaces" ? [PERSONAL] : account);
  }
  const text = await request.text();
  server.received.push({
    path,
    body: text === "" ? undefined : JSON.parse(text),
  });
  const refuse = server.refusals.get(path);

  if (refuse !== undefined) {
    return refuse();
  }

  if (path === SIGN_UP_PATH) {
    return Response.json({ id: SIGN_UP_ID }, { status: 202 });
  }

  if (path === NEW_CODE_PATH) {
    return new Response(null, { status: 204 });
  }
  server.isSignedIn = true;

  return Response.json(account, { status: 201 });
};

beforeEach(() => {
  Object.assign(server, {
    isSignedIn: false,
    isReachable: true,
    refusals: new Map(),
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
const codeField = () => field(CODE_STRINGS.label);
const click = (name: string) => {
  fireEvent.click(screen.getByRole("button", { name }));
};
const type = (input: HTMLInputElement, value: string) => {
  fireEvent.change(input, { target: { value } });
};

const openForm = async () => {
  await router.navigate(PATHS.signUp);
  show();
  await field(SIGN_UP_STRINGS.name);
};

const sendForm = async (
  values: Partial<typeof VALUES> = {},
  confirmation = values.password ?? VALUES.password,
) => {
  const { name, email, password } = { ...VALUES, ...values };
  type(await field(SIGN_UP_STRINGS.name), name);
  type(await field(SIGN_UP_STRINGS.email), email);
  type(await field(SIGN_UP_STRINGS.password), password);
  type(await field(PASSWORD_STRINGS.confirm), confirmation);
  click(SIGN_UP_STRINGS.submit);
};

const openCode = async () => {
  await openForm();
  await sendForm();

  return codeField();
};

const sendCode = async (code = CODE) => {
  type(await codeField(), code);
  click(CODE_STRINGS.submit);
};

const findAlert = async (text: string) => {
  await waitFor(() => {
    expect(
      screen.getAllByRole("alert").map(({ textContent }) => textContent),
    ).toContainEqual(expect.stringContaining(text));
  });
};

test("the form and the code from the email lead to Home, signed in", async () => {
  await openForm();
  await sendForm({ name: ` ${VALUES.name} `, email: ` ${VALUES.email} ` });

  const code = await codeField();
  await waitFor(() => {
    expect(document.activeElement).toBe(code);
  });
  expect(screen.getByText(VALUES.email)).toBeTruthy();
  await sendCode();

  expect(
    await screen.findByRole("heading", { name: APP_STRINGS.screens.home }),
  ).toBeTruthy();
  expect(server.received).toEqual([
    { path: SIGN_UP_PATH, body: VALUES },
    { path: CONFIRMATION_PATH, body: { code: CODE } },
  ]);
});

test("a signed-in person gets to Home instead", async () => {
  server.isSignedIn = true;
  await router.navigate(PATHS.signUp);
  show();

  await waitFor(() => {
    expect(router.state.location.pathname).toBe(
      workspacePaths(PERSONAL.id).home,
    );
  });
});

describe("the form", () => {
  test("keeps what was typed when the session is checked again", async () => {
    await router.navigate(PATHS.signUp);
    const queryClient = createQueryClient();
    render(
      <QueryClientProvider client={queryClient}>
        <RouterProvider router={router} />
      </QueryClientProvider>,
    );
    type(await field(SIGN_UP_STRINGS.name), VALUES.name);

    await act(() => queryClient.invalidateQueries());

    expect((await field(SIGN_UP_STRINGS.name)).value).toBe(VALUES.name);
  });

  test("does not pull back a person who has left it", async () => {
    let send: () => void = () => undefined;
    const isSent = new Promise<void>((resolve) => {
      send = resolve;
    });
    vi.stubGlobal("fetch", async (request: Request) => {
      if (request.method === "POST") {
        await isSent;
      }

      return answer(request);
    });
    await openForm();
    await sendForm();
    fireEvent.click(screen.getByRole("link", { name: SIGN_UP_STRINGS.signIn }));

    await act(async () => {
      send();
      await vi.waitUntil(() => server.received.length === 1);
      await new Promise((resolve) => setTimeout(resolve));
    });

    expect(router.state.location.pathname).toBe(PATHS.signIn);
  });

  test("checks the password while it is typed", async () => {
    await openForm();
    const password = await field(SIGN_UP_STRINGS.password);
    expect(password.getAttribute("aria-describedby")).toBeNull();

    type(password, "short");
    expect(screen.getByText(PASSWORD_STRINGS.tooShort(5))).toBeTruthy();

    type(password, VALUES.password);
    expect(password.getAttribute("aria-describedby")).toBeNull();
  });

  test("compares the passwords while they are typed", async () => {
    await openForm();
    type(await field(SIGN_UP_STRINGS.password), VALUES.password);
    const confirmation = await field(PASSWORD_STRINGS.confirm);

    type(confirmation, VALUES.password.slice(0, 4));
    expect(confirmation.getAttribute("aria-describedby")).toBeNull();

    type(confirmation, "x");
    expect(screen.getByText(PASSWORD_STRINGS.confirmDifferent)).toBeTruthy();

    type(confirmation, VALUES.password);
    expect(screen.queryByText(PASSWORD_STRINGS.confirmDifferent)).toBeNull();
  });

  test("is not sent with two different passwords", async () => {
    await openForm();
    await sendForm({}, "");
    expect(screen.getByText(PASSWORD_STRINGS.confirmMissing)).toBeTruthy();

    await sendForm({}, "another phrase");
    expect(screen.getByText(PASSWORD_STRINGS.confirmDifferent)).toBeTruthy();
    const confirmation = await field(PASSWORD_STRINGS.confirm);
    expect(document.activeElement).toBe(confirmation);
    expect(server.received).toEqual([]);

    type(confirmation, VALUES.password);
    expect(screen.queryByText(PASSWORD_STRINGS.confirmDifferent)).toBeNull();
    click(SIGN_UP_STRINGS.submit);
    expect(await codeField()).toBeTruthy();
    expect(server.received).toEqual([{ path: SIGN_UP_PATH, body: VALUES }]);
  });

  test("password managers recognise the fields", async () => {
    await openForm();
    const fields = await Promise.all(
      [
        SIGN_UP_STRINGS.name,
        SIGN_UP_STRINGS.email,
        SIGN_UP_STRINGS.password,
        PASSWORD_STRINGS.confirm,
      ].map(field),
    );

    expect(
      fields.map((input) => [input.type, input.name, input.autocomplete]),
    ).toEqual([
      ["text", "name", "name"],
      ["email", "email", "username"],
      ["password", "password", "new-password"],
      ["password", "password-confirmation", "new-password"],
    ]);
    expect(new Set(fields.map(({ form }) => form)).size).toBe(1);
  });

  test("says next to each field what is wrong, and sends nothing", async () => {
    await openForm();
    await sendForm({ name: " ", email: "person", password: "short" });

    expect(screen.getByText(SIGN_UP_STRINGS.nameMissing)).toBeTruthy();
    expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
    expect(screen.getByText(PASSWORD_STRINGS.tooShort(5))).toBeTruthy();
    expect(document.activeElement).toBe(await field(SIGN_UP_STRINGS.name));
    expect(server.received).toEqual([]);
  });

  test("names the limit for a password that is too long", async () => {
    await openForm();
    await sendForm({ password: "invented".repeat(129) });

    expect(screen.getByText(PASSWORD_STRINGS.tooLong)).toBeTruthy();
    expect(server.received).toEqual([]);

    type(await field(SIGN_UP_STRINGS.password), VALUES.password);
    expect(screen.queryByText(PASSWORD_STRINGS.tooLong)).toBeNull();
  });

  test("shows what the API refuses next to its field and keeps what was typed", async () => {
    server.refusals.set(SIGN_UP_PATH, () =>
      refusal(422, ApiErrorCode.ValidationError, [
        {
          location: ["body", "email"],
          code: "string_pattern",
          message: "",
          position: null,
          label: null,
        },
        {
          location: ["body", "password"],
          code: "weak_password",
          message: "",
          position: null,
          label: null,
        },
      ]),
    );
    await openForm();
    await sendForm();

    expect(await screen.findByText(PASSWORD_STRINGS.tooEasy)).toBeTruthy();
    expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    const email = await field(SIGN_UP_STRINGS.email);
    expect(document.activeElement).toBe(email);
    expect([
      (await field(SIGN_UP_STRINGS.name)).value,
      email.value,
      (await field(SIGN_UP_STRINGS.password)).value,
    ]).toEqual([VALUES.name, VALUES.email, VALUES.password]);
  });

  test.each([
    [ApiErrorCode.TooManyAttempts, 429, SHARED_STRINGS.tooManyEmails],
    [ApiErrorCode.InternalError, 500, FAILED.other],
  ])("explains %s", async (code, status, { title }) => {
    server.refusals.set(SIGN_UP_PATH, () => refusal(status, code));
    await openForm();
    await sendForm();

    await findAlert(title);
  });

  test("explains a lost connection", async () => {
    await openForm();
    server.isReachable = false;
    await sendForm();

    await findAlert(SHARED_STRINGS.states.lostConnection.title);
  });
});

describe("the code", () => {
  test("is one field that a phone can fill in", async () => {
    const code = await openCode();

    expect(screen.getAllByRole("textbox")).toEqual([code]);
    expect([code.autocomplete, code.inputMode]).toEqual([
      "one-time-code",
      "numeric",
    ]);
    type(code, "482 913");
    expect(code.value).toBe(CODE);
  });

  test("is found in a pasted line of the email", async () => {
    const code = await openCode();
    type(code, "1");

    fireEvent.paste(code, {
      clipboardData: { getData: () => `${CODE} is your Sample Hub code` },
    });

    expect(code.value).toBe(CODE);
  });

  test("keeps its other digits when one is pasted", async () => {
    const code = await openCode();
    type(code, CODE);

    // Not cancelled: the browser inserts the digit where the cursor is.
    expect(
      fireEvent.paste(code, { clipboardData: { getData: () => "5" } }),
    ).toBe(true);
    expect(code.value).toBe(CODE);
  });

  test("does not take letters", async () => {
    const code = await openCode();
    type(code, "48");
    type(code, "4x");

    expect(code.value).toBe("48");
  });

  test.each([
    ["Home", [0, 1]],
    ["End", [6, 6]],
  ])("%s goes to one end of it", async (key, selection) => {
    const code = await openCode();
    type(code, CODE);
    code.setSelectionRange(3, 4);
    fireEvent.keyDown(code, { key });

    expect([code.selectionStart, code.selectionEnd]).toEqual(selection);
  });

  test("is corrected digit by digit", async () => {
    const code = await openCode();
    type(code, CODE);
    code.setSelectionRange(6, 6);
    fireEvent.keyDown(code, { key: "ArrowLeft" });
    fireEvent.keyDown(code, { key: "ArrowLeft" });

    expect([code.selectionStart, code.selectionEnd]).toEqual([4, 5]);
  });

  test("with fewer than 6 digits is not sent", async () => {
    await openCode();
    await sendCode("4829");

    await findAlert(CODE_STRINGS.incomplete);
    expect(server.received).toHaveLength(1);
  });

  test.each([
    [ApiErrorCode.WrongCode, 400, CODE_STRINGS.wrong],
    [ApiErrorCode.CodeExpired, 410, CODE_STRINGS.expired],
  ])("is explained and selected after %s", async (reason, status, text) => {
    server.refusals.set(CONFIRMATION_PATH, () => refusal(status, reason));
    const code = await openCode();
    await sendCode();

    await findAlert(text);
    expect(code.getAttribute("aria-invalid")).toBe("true");
    expect(document.activeElement).toBe(code);
    expect([code.selectionStart, code.selectionEnd]).toEqual([0, 6]);

    type(code, "4");
    expect(screen.queryByText(text)).toBeNull();
  });

  test("can be sent again, which empties the field", async () => {
    server.refusals.set(CONFIRMATION_PATH, () =>
      refusal(410, ApiErrorCode.CodeExpired),
    );
    const code = await openCode();
    await sendCode();
    await findAlert(CODE_STRINGS.expired);

    click(CODE_STRINGS.sendNew);

    expect(await screen.findByText(CODE_STRINGS.newCodeSent)).toBeTruthy();
    expect(screen.queryByText(CODE_STRINGS.expired)).toBeNull();
    expect(code.value).toBe("");
    expect(document.activeElement).toBe(code);
    expect(server.received.at(-1)?.path).toBe(NEW_CODE_PATH);
  });

  test("is not sent again after too many emails, and it says why", async () => {
    server.refusals.set(NEW_CODE_PATH, () =>
      refusal(429, ApiErrorCode.TooManyAttempts),
    );
    await openCode();
    click(CODE_STRINGS.sendNew);

    await findAlert(SHARED_STRINGS.tooManyEmails.title);
  });

  test("is no longer asked for when the sign-up is closed", async () => {
    server.refusals.set(NEW_CODE_PATH, () =>
      refusal(404, ApiErrorCode.NotFound),
    );
    await openCode();
    click(CODE_STRINGS.sendNew);

    await findAlert(FAILED.signUpGone.title);
    const button = screen.getByRole("button", {
      name: FAILED.signUpGone.action,
    });
    expect(screen.getAllByRole("button")).toEqual([button]);
    expect(document.activeElement).toBe(button);
    expect(screen.queryByLabelText(CODE_STRINGS.label)).toBeNull();

    fireEvent.click(button);
    expect((await field(SIGN_UP_STRINGS.name)).value).toBe(VALUES.name);
  });

  test("can go to another address, without filling in the rest again", async () => {
    await openCode();
    click(CODE_STRINGS.changeEmail);

    const email = await field(SIGN_UP_STRINGS.email);
    expect([
      (await field(SIGN_UP_STRINGS.name)).value,
      email.value,
      (await field(SIGN_UP_STRINGS.password)).value,
    ]).toEqual([VALUES.name, VALUES.email, VALUES.password]);
    expect((await field(PASSWORD_STRINGS.confirm)).value).toBe(VALUES.password);
    type(email, "another@example.com");
    click(SIGN_UP_STRINGS.submit);

    expect(await screen.findByText("another@example.com")).toBeTruthy();
  });

  test("is still asked for after the page was loaded again", async () => {
    await openCode();
    const { state } = router.state.location as { state: unknown };
    expect(JSON.stringify(state)).not.toContain(VALUES.password);

    cleanup();
    await act(() => router.navigate(PATHS.signUp, { state }));
    show();

    expect(await codeField()).toBeTruthy();
    expect(screen.getByText(VALUES.email)).toBeTruthy();
  });
});
