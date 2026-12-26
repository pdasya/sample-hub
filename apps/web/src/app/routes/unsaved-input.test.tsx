import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { MEMBERS_STRINGS } from "@pages/members/config/strings";
import { SIGN_IN_STRINGS } from "@pages/sign-in/config/strings";
import {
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

const { newSpace, signedOut, unsaved } = APP_STRINGS;
const PERSON: Schema<"CurrentAccount"> = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
};
const OTHER_PERSON: Schema<"CurrentAccount"> = {
  id: "00000000-0000-0000-0000-000000000002",
  name: "Another Invented Person",
  email: "another@example.com",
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
const GROUP: Schema<"WorkspaceSummary"> = {
  ...PERSONAL,
  id: "00000000-0000-0000-0000-0000000000a2",
  is_personal: false,
  name: "Invented Group",
  can_edit: true,
  can_manage: true,
};
const TYPED_NAME = "Invented Lab";
const LOADED_KEY = ["/api/samples"];

/** Stands in for the API. Without an account the session has ended. */
const server = {
  account: PERSON as Schema<"CurrentAccount"> | undefined,
  isReachable: true,
};

const answer = (request: Request): Promise<Response> => {
  if (!server.isReachable) {
    return Promise.reject(new TypeError("Failed to fetch"));
  }

  if (request.method === "DELETE") {
    server.account = undefined;

    return Promise.resolve(new Response(null, { status: 204 }));
  }

  if (server.account === undefined) {
    return Promise.resolve(
      Response.json(
        { code: ApiErrorCode.NotSignedIn, message: "", details: [] },
        { status: 401 },
      ),
    );
  }

  const answers: Record<string, unknown> = {
    "/api/session": server.account,
    "/api/workspaces": [PERSONAL, GROUP],
  };

  return Promise.resolve(
    Response.json(answers[new URL(request.url).pathname] ?? []),
  );
};

beforeEach(() => {
  Object.assign(server, { account: PERSON, isReachable: true });
  vi.stubGlobal("fetch", answer);
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
  vi.stubGlobal(
    "ResizeObserver",
    class {
      observe = vi.fn();
      unobserve = vi.fn();
      disconnect = vi.fn();
    },
  );
  Element.prototype.scrollIntoView = vi.fn();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const open = async (address: string) => {
  await router.navigate(address);
  const queryClient = createQueryClient();
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByText(PERSON.name);
  queryClient.setQueryData(LOADED_KEY, ["INVENTED-01"]);

  /** What the browser does when the person returns to this tab. */
  const returnToTab = () => act(() => queryClient.invalidateQueries());

  return { queryClient, returnToTab };
};

const openSpaceForm = async () => {
  const [switcher] = await screen.findAllByRole("button", {
    name: new RegExp(`^${APP_STRINGS.space} `),
  });
  fireEvent.keyDown(switcher as HTMLElement, { key: "Enter" });
  fireEvent.click(
    await screen.findByRole("menuitem", { name: newSpace.title }),
  );

  return screen.findByLabelText<HTMLInputElement>(newSpace.name);
};

const typeName = async () => {
  const field = await openSpaceForm();
  await waitFor(() => {
    expect(document.activeElement).toBe(field);
  });
  fireEvent.change(field, { target: { value: TYPED_NAME } });

  return field;
};

const findCover = () =>
  screen.findByRole("alertdialog", { name: signedOut.title });

const findSignInScreen = () =>
  screen.findByRole("heading", { name: SIGN_IN_STRINGS.title });

test("typed input waits under a cover until the same person has signed in again", async () => {
  const { returnToTab } = await open(workspacePaths(PERSONAL.id).series);
  const field = await typeName();

  server.account = undefined;
  await returnToTab();

  const cover = await findCover();
  expect(cover.textContent).toContain(signedOut.explanation);
  expect(
    screen.getByRole("link", { name: signedOut.signIn }).getAttribute("target"),
  ).toBe("_blank");
  await waitFor(() => {
    expect(cover.contains(document.activeElement)).toBe(true);
  });
  // The address did not change, so nothing was unmounted on the way.
  expect(router.state.location.pathname).toBe(
    workspacePaths(PERSONAL.id).series,
  );

  server.account = PERSON;
  await returnToTab();

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  expect(screen.getByLabelText(newSpace.name)).toBe(field);
  expect(field.value).toBe(TYPED_NAME);
  await waitFor(() => {
    expect(document.activeElement).toBe(field);
  });
});

test("another person gets neither the input nor what was loaded", async () => {
  const { queryClient, returnToTab } = await open(
    workspacePaths(PERSONAL.id).series,
  );
  await typeName();
  server.account = undefined;
  await returnToTab();
  await findCover();

  server.account = OTHER_PERSON;
  await returnToTab();

  expect(await screen.findByText(OTHER_PERSON.name)).toBeTruthy();
  await waitFor(() => {
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(screen.queryByDisplayValue(TYPED_NAME)).toBeNull();
  expect(queryClient.getQueryData(LOADED_KEY)).toBeUndefined();
});

test("signing in in a window next to this one is noticed too", async () => {
  const { returnToTab } = await open(workspacePaths(PERSONAL.id).series);
  await typeName();
  server.account = undefined;
  await returnToTab();
  await findCover();

  server.account = PERSON;
  fireEvent.focus(window);

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
});

test("the cover stays when the server cannot be reached", async () => {
  const { queryClient, returnToTab } = await open(
    workspacePaths(PERSONAL.id).series,
  );
  await typeName();
  server.account = undefined;
  await returnToTab();
  await findCover();

  server.isReachable = false;
  // The query is repeated once by itself, after a second.
  await act(() =>
    queryClient.invalidateQueries({ queryKey: sessionQuery.queryKey }),
  );

  expect(await findCover()).toBeTruthy();
});

test("giving up the input leads to signing in and back, and drops what was loaded", async () => {
  const { queryClient, returnToTab } = await open(
    workspacePaths(PERSONAL.id).series,
  );
  await typeName();
  server.account = undefined;
  await returnToTab();
  await findCover();

  fireEvent.click(screen.getByRole("link", { name: signedOut.discard }));

  expect(await findSignInScreen()).toBeTruthy();
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(queryClient.getQueryData(LOADED_KEY)).toBeUndefined();
  expect(router.state.location.state).toMatchObject({
    returnPath: workspacePaths(PERSONAL.id).series,
  });
});

test("Back under the cover neither leaves nor asks later", async () => {
  await router.navigate(workspacePaths(PERSONAL.id).home);
  const { returnToTab } = await open(workspacePaths(PERSONAL.id).series);
  const field = await typeName();
  server.account = undefined;
  await returnToTab();
  await findCover();

  await act(() => router.navigate(-1));
  server.account = PERSON;
  await returnToTab();

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  expect(router.state.location.pathname).toBe(
    workspacePaths(PERSONAL.id).series,
  );
  expect(field.value).toBe(TYPED_NAME);
});

test("an open form without input leads to signing in", async () => {
  const { returnToTab } = await open(workspacePaths(PERSONAL.id).series);
  const field = await typeName();
  fireEvent.change(field, { target: { value: "" } });

  server.account = undefined;
  await returnToTab();

  expect(await findSignInScreen()).toBeTruthy();
});

test("a refused new space keeps its message and the name", async () => {
  await open(workspacePaths(PERSONAL.id).series);
  const field = await typeName();
  server.account = undefined;

  fireEvent.click(screen.getByRole("button", { name: newSpace.submit }));

  const { title } = SHARED_STRINGS.failedChange.notSignedIn;
  await screen.findByText(title);
  // Time for a wrong reload of the list, which would cover the message.
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(screen.getByText(title)).toBeTruthy();
  expect(field.value).toBe(TYPED_NAME);
});

test("signing out here asks, and then gives up the input", async () => {
  const { queryClient } = await open(workspacePaths(PERSONAL.id).series);
  await typeName();

  fireEvent.click(
    screen.getByRole("button", { name: APP_STRINGS.signOut, hidden: true }),
  );
  const question = await screen.findByRole("alertdialog", {
    name: unsaved.signOut.title,
  });
  expect(server.account).toBe(PERSON);
  fireEvent.click(
    within(question).getByRole("button", { name: unsaved.signOut.confirm }),
  );

  expect(await findSignInScreen()).toBeTruthy();
  expect(router.state.location.pathname).toBe(PATHS.signIn);
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(queryClient.getQueryData(LOADED_KEY)).toBeUndefined();
});

test.each([
  [
    "address",
    () => {
      fireEvent.change(screen.getByLabelText(MEMBERS_STRINGS.invite.email), {
        target: { value: "new@example.com" },
      });
    },
  ],
  [
    "role",
    () => {
      fireEvent.click(
        screen.getByRole("radio", { name: SHARED_STRINGS.roles.editor }),
      );
    },
  ],
])("an invitation with only the %s waits too", async (_, fill) => {
  const { returnToTab } = await open(workspacePaths(GROUP.id).members);
  fireEvent.click(
    await screen.findByRole("button", { name: MEMBERS_STRINGS.invite.open }),
  );
  await screen.findByRole("dialog", { name: MEMBERS_STRINGS.invite.title });
  fill();

  server.account = undefined;
  await returnToTab();

  expect(await findCover()).toBeTruthy();
});
