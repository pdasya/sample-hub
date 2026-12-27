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

import { INVITATION_STRINGS } from "@pages/invitation/config/strings";
import { PASSWORD_RESET_STRINGS } from "@pages/password-reset/config/strings";
import { SIGN_IN_STRINGS } from "@pages/sign-in/config/strings";
import { SIGN_UP_STRINGS } from "@pages/sign-up/config/strings";
import { ApiErrorCode, createQueryClient, type Schema } from "@shared/api";
import { SHARED_STRINGS, workspacePaths } from "@shared/config";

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

const { signedOut, answers, otherAccount, ended, brokenLink, failed } =
  INVITATION_STRINGS;
const INVITATION_ID = "00000000-0000-0000-0000-0000000000b1";
const INVITATION_PATH = `/invitations/${INVITATION_ID}`;
const API_PATH = `/api${INVITATION_PATH}`;
const ANSWER_PATH = `${API_PATH}/answer`;
const INVITED = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "Person@example.com",
};
const OTHER = {
  id: "00000000-0000-0000-0000-000000000002",
  name: "Another Person",
  email: "another@example.com",
};
const GROUP: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a2",
  is_personal: false,
  name: "Invented Group",
  version: 1,
  role: "editor",
  can_edit: true,
  can_manage: false,
};
const OPEN: Schema<"InvitationView"> = {
  state: "open",
  details: {
    email: "person@example.com",
    workspace_name: "Invented Group",
    role: "editor",
    invited_by_name: "Invented Owner",
    invited_by_email: "owner@example.com",
    expires_at: "2027-01-02T12:00:00Z",
  },
};
const PASSWORD = "an invented phrase";

const refusal = (status: number, code: ApiErrorCode) =>
  Response.json({ code, message: "for developers", details: [] }, { status });

/** Stands in for the API. `refusals` holds the answer of a path that refuses. */
const server = {
  account: undefined as typeof INVITED | undefined,
  invitation: OPEN,
  workspaces: [] as Schema<"WorkspaceSummary">[],
  refusals: new Map<string, () => Response>(),
  received: [] as { path: string; body: unknown }[],
};

const read = (path: string) => {
  if (path === API_PATH) {
    return Response.json(server.invitation);
  }

  if (server.account === undefined) {
    return refusal(401, ApiErrorCode.NotSignedIn);
  }

  return Response.json(
    path === "/api/workspaces" ? server.workspaces : server.account,
  );
};

const change = (path: string, body: unknown) => {
  if (path === ANSWER_PATH) {
    const isAccepted = (body as Schema<"InvitationAnswer">).answer === "accept";
    server.invitation = {
      state: isAccepted ? "accepted" : "declined",
      details: null,
    };
    server.workspaces = isAccepted ? [GROUP] : [];

    return Response.json({ workspace_id: isAccepted ? GROUP.id : null });
  }

  if (path === "/api/sign-ups") {
    return Response.json({ id: INVITED.id }, { status: 202 });
  }
  server.account = INVITED;

  return Response.json(INVITED);
};

const answer = async (request: Request): Promise<Response> => {
  const path = new URL(request.url).pathname;
  const refuse = server.refusals.get(path);

  if (request.method === "GET") {
    return refuse?.() ?? read(path);
  }

  if (request.method === "DELETE") {
    server.account = undefined;

    return new Response(null, { status: 204 });
  }
  const body: unknown = await request.json();
  server.received.push({ path, body });

  return refuse?.() ?? change(path, body);
};

beforeEach(() => {
  Object.assign(server, {
    account: undefined,
    invitation: OPEN,
    workspaces: [],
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

const open = async (path = INVITATION_PATH) => {
  await router.navigate(path);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
};

const click = async (role: "button" | "link", name: string) => {
  fireEvent.click(await screen.findByRole(role, { name }));
};
const field = (label: string) =>
  screen.findByLabelText<HTMLInputElement>(label);
const type = async (label: string, value: string) => {
  fireEvent.change(await field(label), { target: { value } });
};
const findHeading = (name: string) => screen.findByRole("heading", { name });

const signIn = async () => {
  expect((await field(SIGN_IN_STRINGS.email)).value).toBe(OPEN.details?.email);
  await type(SIGN_IN_STRINGS.password, PASSWORD);
  await click("button", SIGN_IN_STRINGS.submit);
};

const accept = async () => {
  await screen.findByRole("button", { name: answers.accept.action });
  // The page is drawn a moment before its effects run. Without them it does not hear the answer,
  // which comes at once here and never that fast over a network.
  await waitFor(() => {
    expect(document.activeElement?.tagName).toBe("H1");
  });
  await click("button", answers.accept.action);
  await findHeading(APP_STRINGS.screens.home);
  expect(router.state.location.pathname).toBe(workspacePaths(GROUP.id).home);
  expect(server.received).toContainEqual({
    path: ANSWER_PATH,
    body: { answer: "accept" },
  });
};

test("shows who invites whom, where and with which role", async () => {
  await open();
  await findHeading(INVITATION_STRINGS.title);

  const page = document.querySelector("main")?.textContent;

  for (const text of [
    "Invented Owner",
    "owner@example.com",
    "Invented Group",
    SHARED_STRINGS.roles.editor,
    INVITATION_STRINGS.roleAccess.editor,
    "person@example.com",
    "January 2, 2027",
  ]) {
    expect(page).toContain(text);
  }
});

test("a person with an account signs in and is in the workspace after accepting", async () => {
  await open();
  await click("link", signedOut.signIn);
  await signIn();

  await accept();
});

test("a person without an account signs up and comes back to the invitation", async () => {
  await open();
  await click("link", signedOut.signUp);
  expect((await field(SIGN_UP_STRINGS.email)).value).toBe(OPEN.details?.email);
  await type(SIGN_UP_STRINGS.name, INVITED.name);
  await type(SIGN_UP_STRINGS.password, PASSWORD);
  await type(SHARED_STRINGS.newPassword.confirm, PASSWORD);
  await click("button", SIGN_UP_STRINGS.submit);
  await type(SHARED_STRINGS.emailCode.label, "482913");
  await click("button", SHARED_STRINGS.emailCode.submit);

  await accept();
});

test("the invitation is not lost on the way between the forms", async () => {
  await open();
  await click("link", signedOut.signUp);
  await click("link", SIGN_UP_STRINGS.signIn);
  await click("link", SIGN_IN_STRINGS.forgotPassword);
  expect((await field(PASSWORD_RESET_STRINGS.email)).value).toBe(
    OPEN.details?.email,
  );
  await click("link", PASSWORD_RESET_STRINGS.backToSignIn);
  await signIn();

  expect(
    await screen.findByRole("button", { name: answers.accept.action }),
  ).toBeTruthy();
  expect(router.state.location.pathname).toBe(INVITATION_PATH);
});

test("a signed-in person sees a workspace that an old list does not have", async () => {
  server.account = INVITED;
  await router.navigate("/");
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("alert");
  await router.navigate(INVITATION_PATH);

  await accept();
});

test("another account sees which address is invited, and can sign out", async () => {
  server.account = OTHER;
  await open();

  expect(await screen.findByText(otherAccount.title)).toBeTruthy();
  expect(
    screen.getByText(
      otherAccount.explanation("person@example.com", OTHER.email),
    ),
  ).toBeTruthy();
  expect(
    screen.queryByRole("button", { name: answers.accept.action }),
  ).toBeNull();

  await click("button", otherAccount.signOut);
  await screen.findByRole("link", { name: signedOut.signIn });
  await waitFor(() => {
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { name: INVITATION_STRINGS.title }),
    );
  });
});

test("signing out forgets the account although the check afterwards fails", async () => {
  server.account = OTHER;
  await open();
  await screen.findByRole("button", { name: otherAccount.signOut });
  server.refusals.set("/api/session", () =>
    refusal(500, ApiErrorCode.InternalError),
  );
  await click("button", otherAccount.signOut);

  expect(
    await screen.findByText(SHARED_STRINGS.states.error.title),
  ).toBeTruthy();
  expect(screen.queryByText(otherAccount.title)).toBeNull();
});

test("trying the check of the session again does not look like being signed out", async () => {
  server.account = INVITED;
  server.refusals.set("/api/session", () =>
    refusal(500, ApiErrorCode.InternalError),
  );
  await open();
  const retry = await screen.findByRole("button", {
    name: SHARED_STRINGS.states.error.retry,
  });
  server.refusals.clear();
  let letAnswer: () => void = () => undefined;
  const isAllowed = new Promise<void>((resolve) => {
    letAnswer = resolve;
  });
  vi.stubGlobal("fetch", async (request: Request) => {
    await isAllowed;

    return answer(request);
  });
  fireEvent.click(retry);

  await waitFor(() => {
    expect(retry.isConnected).toBe(false);
  });
  expect(screen.queryByRole("link", { name: signedOut.signIn })).toBeNull();

  letAnswer();
  await screen.findByRole("button", { name: answers.accept.action });
  await waitFor(() => {
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { name: INVITATION_STRINGS.title }),
    );
  });
});

test("declining says so, also without a further answer, and opens no workspace", async () => {
  server.account = INVITED;
  await open();
  await screen.findByRole("button", { name: answers.decline.action });
  server.refusals.set(API_PATH, () => refusal(500, ApiErrorCode.InternalError));
  await click("button", answers.decline.action);

  const heading = await findHeading(ended.declined.title);
  await waitFor(() => {
    expect(document.activeElement).toBe(heading);
  });
  expect(server.received).toEqual([
    { path: ANSWER_PATH, body: { answer: "decline" } },
  ]);
});

test.each(["expired", "accepted", "declined", "revoked", "replaced"] as const)(
  "explains that an invitation is %s",
  async (state) => {
    server.invitation = { state, details: null };
    await open();

    await findHeading(ended[state].title);
    expect(screen.getByText(ended[state].explanation)).toBeTruthy();
    expect(screen.queryByRole("button")).toBeNull();
  },
);

test.each([
  [404, ApiErrorCode.NotFound],
  [422, ApiErrorCode.ValidationError],
])("explains a link that does not work (%i)", async (status, code) => {
  server.refusals.set(API_PATH, () => refusal(status, code));
  await open();

  await findHeading(brokenLink.title);
});

test("a late answer does not pull back a person who has left", async () => {
  server.account = INVITED;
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
  await open();
  await click("button", answers.accept.action);
  await act(() => router.navigate("/somewhere-else"));

  await act(async () => {
    send();
    await vi.waitUntil(() => server.received.length === 1);
    await new Promise((resolve) => setTimeout(resolve));
  });

  expect(router.state.location.pathname).toBe("/somewhere-else");
});

describe("a refused answer", () => {
  test("explains an invitation that was revoked in the meantime", async () => {
    server.account = INVITED;
    await open();
    await screen.findByRole("button", { name: answers.accept.action });
    server.invitation = { state: "revoked", details: null };
    server.refusals.set(ANSWER_PATH, () =>
      refusal(410, ApiErrorCode.InvitationEnded),
    );
    await click("button", answers.accept.action);

    await findHeading(ended.revoked.title);
  });

  test("leads to signing in if the session has ended", async () => {
    server.account = INVITED;
    await open();
    await screen.findByRole("button", { name: answers.accept.action });
    server.account = undefined;
    server.refusals.set(ANSWER_PATH, () =>
      refusal(401, ApiErrorCode.NotSignedIn),
    );
    await click("button", answers.accept.action);
    await screen.findByRole("link", { name: signedOut.signIn });

    // Signed in again in another tab.
    server.account = INVITED;
    act(() => {
      window.dispatchEvent(new Event("visibilitychange"));
    });

    await screen.findByRole("button", { name: answers.accept.action });
    expect(screen.queryByRole("alert")).toBeNull();
  });

  test("keeps the form after another failure", async () => {
    server.account = INVITED;
    server.refusals.set(ANSWER_PATH, () =>
      refusal(500, ApiErrorCode.InternalError),
    );
    await open();
    await click("button", answers.accept.action);

    await waitFor(() => {
      expect(screen.getByRole("alert").textContent).toContain(failed.title);
    });
    expect(
      screen.getByRole("button", { name: answers.accept.action }),
    ).toBeTruthy();
  });
});
