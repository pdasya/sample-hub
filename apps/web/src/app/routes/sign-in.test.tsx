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
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { SIGN_IN_STRINGS } from "@pages/sign-in/config/strings";
import { SIGN_UP_STRINGS } from "@pages/sign-up/config/strings";
import {
  ApiError,
  ApiErrorCode,
  createQueryClient,
  type Schema,
  sessionQuery,
} from "@shared/api";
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

const PERSON: Schema<"CurrentAccount"> = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
};
const PASSWORD = "invented-password";
const PERSONAL: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_edit: true,
  can_manage: false,
};
const SCREENS = workspacePaths(PERSONAL.id);

const refusal = (status: number, code: ApiErrorCode) =>
  Response.json({ code, message: "for developers", details: [] }, { status });

/** Stands in for the API. `signInAnswer` replaces its answer to the next attempts to sign in. */
const server = {
  account: PERSON,
  isSignedIn: false,
  isReachable: true,
  signInAnswer: undefined as (() => Response) | undefined,
  received: [] as unknown[],
};

const answer = async (request: Request): Promise<Response> => {
  if (!server.isReachable) {
    throw new TypeError("Failed to fetch");
  }

  if (request.method === "POST") {
    server.received.push(await request.json());

    if (server.signInAnswer !== undefined) {
      return server.signInAnswer();
    }
    server.isSignedIn = true;
  }

  if (request.method === "DELETE") {
    server.isSignedIn = false;

    return new Response(null, { status: 204 });
  }

  if (!server.isSignedIn) {
    return refusal(401, ApiErrorCode.NotSignedIn);
  }

  const path = new URL(request.url).pathname;

  if (path.endsWith("/series")) {
    return Response.json([]);
  }

  return Response.json(
    path === "/api/workspaces" ? [PERSONAL] : server.account,
  );
};

beforeEach(() => {
  Object.assign(server, {
    account: PERSON,
    isSignedIn: false,
    isReachable: true,
    signInAnswer: undefined,
    received: [],
  });
  vi.stubGlobal("fetch", answer);
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = vi.fn();
      unobserve = vi.fn();
      disconnect = vi.fn();
    },
  );
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const open = async (address: string, state?: unknown) => {
  await router.navigate(address, { state });
  const queryClient = createQueryClient();
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );

  return queryClient;
};

const emailField = () =>
  screen.findByLabelText<HTMLInputElement>(SIGN_IN_STRINGS.email);
const passwordField = () =>
  screen.getByLabelText<HTMLInputElement>(SIGN_IN_STRINGS.password);
const submit = () => {
  fireEvent.click(screen.getByRole("button", { name: SIGN_IN_STRINGS.submit }));
};

const signIn = async (email = PERSON.email, password = PASSWORD) => {
  fireEvent.change(await emailField(), { target: { value: email } });
  fireEvent.change(passwordField(), { target: { value: password } });
  submit();
};

const currentAddress = () => {
  const { pathname, search, hash } = router.state.location;

  return `${pathname}${search}${hash}`;
};

test("after signing in, the page that sent the person to sign in opens", async () => {
  await open(`${SCREENS.samples}?search=INVENTED-01#row`);
  await signIn(` ${PERSON.email} `);

  expect(
    await screen.findByRole("heading", { name: APP_STRINGS.screens.samples }),
  ).toBeTruthy();
  expect(currentAddress()).toBe(`${SCREENS.samples}?search=INVENTED-01#row`);
  expect(server.received).toEqual([
    { email: PERSON.email, password: PASSWORD },
  ]);
});

test("the sign-in screen opened directly leads to Home", async () => {
  await open(PATHS.signIn);
  await signIn();

  await waitFor(() => {
    expect(currentAddress()).toBe(SCREENS.home);
  });
});

test.each([PATHS.signIn, PATHS.signUp])(
  "a signed-in person who comes back to %s does not see its form",
  async (path) => {
    server.isSignedIn = true;
    let letAnswer: () => void = () => undefined;
    const isAllowed = new Promise<void>((resolve) => {
      letAnswer = resolve;
    });
    vi.stubGlobal("fetch", async (request: Request) => {
      await isAllowed;

      return answer(request);
    });
    await open(path);

    expect(screen.getByRole("status")).toBeTruthy();
    expect(screen.queryByRole("heading")).toBeNull();

    letAnswer();
    expect(
      await screen.findByRole("heading", { name: APP_STRINGS.screens.home }),
    ).toBeTruthy();
  },
);

test.each([PATHS.signIn, PATHS.signUp])(
  "a failed check of the session does not show %s to a signed-in person",
  async (path) => {
    server.isSignedIn = true;
    const queryClient = await open(SCREENS.series);
    await screen.findByText(PERSON.name);
    server.isReachable = false;
    await queryClient.invalidateQueries({ queryKey: sessionQuery.queryKey });

    await act(() => router.navigate(path));

    expect(
      await screen.findByRole("heading", { name: APP_STRINGS.screens.home }),
    ).toBeTruthy();
  },
);

test("an address of another site is not opened after signing in", async () => {
  server.isSignedIn = true;
  await open(PATHS.signIn, { returnPath: "//example.com" });

  await waitFor(() => {
    expect(currentAddress()).toBe(SCREENS.home);
  });
});

test("the link for a person without an account opens without signing in", async () => {
  await open(PATHS.signIn);
  fireEvent.click(
    await screen.findByRole("link", { name: SIGN_IN_STRINGS.signUp }),
  );

  expect(
    await screen.findByRole("heading", { name: SIGN_UP_STRINGS.title }),
  ).toBeTruthy();
  expect(currentAddress()).toBe(PATHS.signUp);
});

test("password managers recognise the fields", async () => {
  await open(PATHS.signIn);

  const email = await emailField();
  expect([email.type, email.name, email.autocomplete]).toEqual([
    "email",
    "email",
    "username",
  ]);
  const password = passwordField();
  expect([password.type, password.name, password.autocomplete]).toEqual([
    "password",
    "password",
    "current-password",
  ]);
  expect(email.form).toBe(password.form);
});

test.each([
  [ApiErrorCode.WrongCredentials, 401, SIGN_IN_STRINGS.failed.wrongCredentials],
  [ApiErrorCode.TooManyAttempts, 429, SIGN_IN_STRINGS.failed.tooManyAttempts],
  [ApiErrorCode.InternalError, 500, SIGN_IN_STRINGS.failed.other],
])("%s is explained and the email stays", async (code, status, texts) => {
  server.signInAnswer = () => refusal(status, code);
  await open(PATHS.signIn);
  await signIn();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain(texts.title);
  expect(alert.textContent).toContain(texts.explanation);
  expect((await emailField()).value).toBe(PERSON.email);
});

test("after a wrong password the next one can be typed straight away", async () => {
  server.signInAnswer = () => refusal(401, ApiErrorCode.WrongCredentials);
  await open(PATHS.signIn);
  await signIn();
  await screen.findByRole("alert");

  const password = passwordField();
  await waitFor(() => {
    expect(document.activeElement).toBe(password);
  });
  expect([password.selectionStart, password.selectionEnd]).toEqual([
    0,
    PASSWORD.length,
  ]);
});

test("the message about the last attempt goes away when the next one is not sent", async () => {
  server.signInAnswer = () => refusal(401, ApiErrorCode.WrongCredentials);
  await open(PATHS.signIn);
  await signIn();
  await screen.findByRole("alert");

  await signIn(PERSON.email, "");

  expect(screen.getByText(SIGN_IN_STRINGS.passwordMissing)).toBeTruthy();
  await waitFor(() => {
    expect(screen.queryByRole("alert")).toBeNull();
  });
  await waitFor(() => {
    expect(document.activeElement).toBe(passwordField());
  });
});

test("a lost connection is explained", async () => {
  await open(PATHS.signIn);
  await emailField();
  server.isReachable = false;
  await signIn();

  expect((await screen.findByRole("alert")).textContent).toContain(
    SHARED_STRINGS.states.lostConnection.title,
  );
});

test("a wrong address or an empty password is not sent", async () => {
  await open(PATHS.signIn);
  await signIn("person", "");

  const email = await emailField();
  await waitFor(() => {
    expect(document.activeElement).toBe(email);
  });
  expect(email.getAttribute("aria-invalid")).toBe("true");
  expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
  expect(screen.getByText(SIGN_IN_STRINGS.passwordMissing)).toBeTruthy();
  expect(server.received).toEqual([]);
});

test("an address longer than the API accepts is not sent", async () => {
  await open(PATHS.signIn);
  await signIn(`${"a".repeat(255 - "@example.com".length)}@example.com`);

  expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
  expect(server.received).toEqual([]);
});

test("what was typed survives a later check of the session", async () => {
  const queryClient = await open(PATHS.signIn);
  fireEvent.change(await emailField(), { target: { value: PERSON.email } });

  await queryClient.invalidateQueries();

  expect((await emailField()).value).toBe(PERSON.email);
});

const OTHER_PERSON = {
  id: "00000000-0000-0000-0000-000000000002",
  name: "Another Invented Person",
  email: "another@example.com",
};

test("a person who signs in in this tab gets nothing that was loaded for another", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  await screen.findByText(PERSON.name);
  queryClient.setQueryData(["/api/samples"], ["INVENTED-01"]);

  server.isSignedIn = false;
  await queryClient.invalidateQueries({ queryKey: ["/api/session"] });
  server.account = OTHER_PERSON;
  await signIn();
  await screen.findByText(OTHER_PERSON.name);

  expect(queryClient.getQueryData(["/api/samples"])).toBeUndefined();
});

test("a person who signs in in another tab gets nothing that was loaded for another", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  await screen.findByText(PERSON.name);
  queryClient.setQueryData(["/api/samples"], ["INVENTED-01"]);

  server.account = OTHER_PERSON;
  await queryClient.invalidateQueries({ queryKey: ["/api/session"] });
  await screen.findByText(OTHER_PERSON.name);

  expect(queryClient.getQueryData(["/api/samples"])).toBeUndefined();
});

test("signing out in another tab drops what was loaded, also when the server is then lost", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  await screen.findByText(PERSON.name);
  queryClient.setQueryData(["/api/samples"], ["INVENTED-01"]);

  server.isSignedIn = false;
  await queryClient.invalidateQueries({ queryKey: ["/api/session"] });
  await emailField();
  expect(queryClient.getQueryData(["/api/samples"])).toBeUndefined();

  server.isReachable = false;
  await queryClient.invalidateQueries({ queryKey: ["/api/session"] });
  await act(() => router.navigate(SCREENS.series));
  expect(screen.queryByText(PERSON.name)).toBeNull();
  expect(
    screen.queryByRole("heading", { name: APP_STRINGS.screens.series }),
  ).toBeNull();
});

test("the first check of the session leaves alone what a public page loads", async () => {
  server.isSignedIn = true;
  const queryClient = createQueryClient();
  queryClient.setQueryData(["/api/invitation"], "INVENTED");

  await queryClient.fetchQuery(sessionQuery);

  expect(queryClient.getQueryData(["/api/invitation"])).toBe("INVENTED");
});

test("the focus follows into the sign-in screen and into the page after it", async () => {
  await open(SCREENS.series);
  const email = await emailField();
  await waitFor(() => {
    expect(document.activeElement).toBe(email);
  });

  await signIn();
  await screen.findByRole("heading", { name: APP_STRINGS.screens.series });

  await waitFor(() => {
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });
});

test("a session that has ended leads to signing in and back", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  await screen.findByRole("heading", { name: APP_STRINGS.screens.series });

  server.isSignedIn = false;
  // Only this request says that the session has ended.
  await queryClient
    .fetchQuery({
      queryKey: ["/api/samples"],
      queryFn: () =>
        Promise.reject(
          new ApiError(401, { code: ApiErrorCode.NotSignedIn, message: "" }),
        ),
    })
    .catch(() => undefined);
  await signIn();

  await waitFor(() => {
    expect(currentAddress()).toBe(SCREENS.series);
  });
});

test("without a connection the open screen stays", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  const heading = { name: APP_STRINGS.screens.series };
  await screen.findByRole("heading", heading);

  server.isReachable = false;
  await queryClient.invalidateQueries();
  expect(screen.getByRole("heading", heading)).toBeTruthy();
});

test("a server that cannot be reached at the start can be tried again", async () => {
  server.isSignedIn = true;
  server.isReachable = false;
  await open(SCREENS.series);
  // The query is repeated once by itself, after a second.
  const retry = await screen.findByRole(
    "button",
    { name: SHARED_STRINGS.states.error.retry },
    { timeout: 4000 },
  );

  server.isReachable = true;
  fireEvent.click(retry);

  expect(
    await screen.findByRole("heading", { name: APP_STRINGS.screens.series }),
  ).toBeTruthy();
});

test("signing out forgets what was loaded and asks to sign in", async () => {
  server.isSignedIn = true;
  const queryClient = await open(SCREENS.series);
  await screen.findByText(PERSON.name);
  queryClient.setQueryData(["/api/samples"], ["INVENTED-01"]);

  fireEvent.click(screen.getByRole("button", { name: APP_STRINGS.signOut }));

  await emailField();
  expect(currentAddress()).toBe(PATHS.signIn);
  expect(queryClient.getQueryData(["/api/samples"])).toBeUndefined();
});

test("signing out leaves the open screen only when the sign-in form can be shown", async () => {
  server.isSignedIn = true;
  await open(SCREENS.series);
  await screen.findByRole("heading", { name: APP_STRINGS.screens.series });
  let letAnswer: () => void = () => undefined;
  const isAllowed = new Promise<void>((resolve) => {
    letAnswer = resolve;
  });
  const checkSession = vi.fn(async (request: Request) => {
    await isAllowed;

    return answer(request);
  });
  vi.stubGlobal("fetch", (request: Request) =>
    request.method === "GET" ? checkSession(request) : answer(request),
  );

  fireEvent.click(screen.getByRole("button", { name: APP_STRINGS.signOut }));
  await waitFor(() => {
    expect(checkSession).toHaveBeenCalled();
  });
  expect(
    screen.getByRole("heading", { name: APP_STRINGS.screens.series }),
  ).toBeTruthy();
  expect(
    screen.getByRole("button", { name: APP_STRINGS.signingOut }),
  ).toBeTruthy();

  letAnswer();
  expect(await emailField()).toBeTruthy();
  expect(currentAddress()).toBe(PATHS.signIn);
});

test("the icon for signing out shows its name on keyboard focus", async () => {
  server.isSignedIn = true;
  await open(SCREENS.series);
  await screen.findByText(PERSON.name);

  const button = screen.getByRole("button", { name: APP_STRINGS.signOut });
  fireEvent.focus(button);

  const hint = await screen.findByRole("tooltip");
  expect(hint.textContent).toBe(APP_STRINGS.signOut);
  expect(button.hasAttribute("aria-describedby")).toBe(false);
});

test("opening the menu on a phone does not put the focus on signing out", async () => {
  server.isSignedIn = true;
  await open(SCREENS.series);
  await screen.findByText(PERSON.name);

  fireEvent.click(screen.getByRole("button", { name: APP_STRINGS.menu }));

  const menu = await screen.findByRole("dialog", { name: APP_STRINGS.menu });
  await waitFor(() => {
    expect(document.activeElement).toBe(menu);
  });
  expect(screen.queryByRole("tooltip")).toBeNull();
});

test("a failed sign-out says so", async () => {
  server.isSignedIn = true;
  await open(SCREENS.series);
  await screen.findByText(PERSON.name);
  server.isReachable = false;

  fireEvent.click(screen.getByRole("button", { name: APP_STRINGS.signOut }));

  expect((await screen.findByRole("alert")).textContent).toBe(
    APP_STRINGS.signOutFailed,
  );
});
