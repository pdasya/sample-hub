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

type Workspace = Schema<"WorkspaceSummary">;

const { newSpace, personalSpace, screens } = APP_STRINGS;
const PERSONAL: Workspace = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_edit: true,
  can_manage: false,
};
const GROUP: Workspace = {
  id: "00000000-0000-0000-0000-0000000000a2",
  is_personal: false,
  name: "Invented Group",
  version: 1,
  role: "viewer",
  can_edit: true,
  can_manage: false,
};
const PERSONAL_TEXT = `${personalSpace.name} · ${personalSpace.access}`;
const CREATED_ID = "00000000-0000-0000-0000-0000000000a3";

/** Stands in for the API. `createAnswer` replaces its answer to a new workspace. */
const server = {
  workspaces: [] as Workspace[],
  createAnswer: undefined as (() => Promise<Response> | Response) | undefined,
  received: [] as unknown[],
};

const answer = async (request: Request): Promise<Response> => {
  if (request.method === "POST") {
    const body = (await request.json()) as Schema<"WorkspaceName">;
    server.received.push(body);

    if (server.createAnswer !== undefined) {
      return server.createAnswer();
    }
    const created: Workspace = {
      ...GROUP,
      id: CREATED_ID,
      name: body.name,
      role: "owner",
    };
    server.workspaces = [...server.workspaces, created];

    return Response.json(created, { status: 201 });
  }

  const path = new URL(request.url).pathname;

  if (path.endsWith("/series")) {
    return Response.json([]);
  }

  return Response.json(
    path === "/api/workspaces"
      ? server.workspaces
      : {
          id: "00000000-0000-0000-0000-000000000001",
          name: "Invented Person",
          email: "person@example.com",
        },
  );
};

beforeEach(() => {
  Object.assign(server, {
    workspaces: [PERSONAL, GROUP],
    createAnswer: undefined,
    received: [],
  });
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
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
};

const currentPath = () => router.state.location.pathname;

/** The sidebar and the header for phones hold one each. CSS hides one of them, but not in jsdom. */
const findSwitcher = async (name: string) => {
  const [switcher] = await screen.findAllByRole("button", {
    name: `${APP_STRINGS.space} ${name}`,
  });

  if (switcher === undefined) {
    throw new Error("No switcher");
  }

  return switcher;
};

const openMenu = async (name: string) => {
  const switcher = await findSwitcher(name);
  switcher.focus();
  fireEvent.keyDown(switcher, { key: "Enter" });

  return within(await screen.findByRole("menu"));
};

const openForm = async () => {
  const menu = await openMenu(PERSONAL_TEXT);
  fireEvent.click(menu.getByRole("menuitem", { name: newSpace.title }));

  return screen.findByLabelText<HTMLInputElement>(newSpace.name);
};

const create = (name: string) => {
  fireEvent.change(screen.getByLabelText(newSpace.name), {
    target: { value: name },
  });
  fireEvent.click(screen.getByRole("button", { name: newSpace.submit }));
};

test("the address without a workspace leads to the personal one", async () => {
  await open(PATHS.home);

  expect(await findSwitcher(PERSONAL_TEXT)).toBeTruthy();
  expect(currentPath()).toBe(workspacePaths(PERSONAL.id).home);
});

test("a link opens its workspace, and the navigation stays in it", async () => {
  await open(workspacePaths(GROUP.id).series);

  expect(await findSwitcher("Invented Group")).toBeTruthy();
  expect(
    screen.getByRole("heading", { name: screens.series, level: 1 }),
  ).toBeTruthy();
  const links = screen
    .getAllByRole("link")
    .map((link) => link.getAttribute("href"))
    .filter((address) => address?.startsWith("/"));
  expect(links).toContain(workspacePaths(GROUP.id).samples);
  expect(
    links.filter(
      (address) => !address?.startsWith(workspacePaths(GROUP.id).home),
    ),
  ).toEqual([]);
});

test("a workspace that the person cannot open shows no screens of it", async () => {
  await open(workspacePaths(CREATED_ID).series);

  expect(
    await screen.findByText(SHARED_STRINGS.states.noAccess.title),
  ).toBeTruthy();
  expect(await findSwitcher(APP_STRINGS.chooseSpace)).toBeTruthy();
  expect(screen.queryByRole("heading", { name: screens.series })).toBeNull();
  expect(screen.queryByRole("navigation")).toBeNull();
});

test("the menu lists each workspace with the role and marks the open one", async () => {
  await open(workspacePaths(GROUP.id).home);
  const menu = await openMenu("Invented Group");

  const items = menu.getAllByRole("menuitem");
  expect(items.map(({ textContent }) => textContent)).toEqual([
    `${personalSpace.name} ${personalSpace.access}`,
    `Invented Group ${SHARED_STRINGS.roles.viewer}`,
    newSpace.title,
  ]);
  expect(items.map((item) => item.getAttribute("aria-current"))).toEqual([
    null,
    "true",
    null,
  ]);
});

test("the keyboard opens another workspace, and the focus follows to its page", async () => {
  await open(workspacePaths(PERSONAL.id).series);
  const menu = await openMenu(PERSONAL_TEXT);
  const [personal, group] = menu.getAllByRole("menuitem");
  await waitFor(() => {
    expect(document.activeElement).toBe(personal);
  });

  fireEvent.keyDown(personal as HTMLElement, { key: "ArrowDown" });
  await waitFor(() => {
    expect(document.activeElement).toBe(group);
  });
  fireEvent.keyDown(group as HTMLElement, { key: "Enter" });

  expect(await findSwitcher("Invented Group")).toBeTruthy();
  expect(currentPath()).toBe(workspacePaths(GROUP.id).home);
  await waitFor(() => {
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });
});

test("a new workspace opens straight after it is created", async () => {
  await open(workspacePaths(PERSONAL.id).home);
  const name = await openForm();
  await waitFor(() => {
    expect(document.activeElement).toBe(name);
  });
  create("  Another Invented Group ");

  expect(await findSwitcher("Another Invented Group")).toBeTruthy();
  expect(currentPath()).toBe(workspacePaths(CREATED_ID).home);
  expect(server.received).toEqual([{ name: "Another Invented Group" }]);
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });
});

test("a workspace without a name is not sent", async () => {
  await open(workspacePaths(PERSONAL.id).home);
  const name = await openForm();
  create("  ");

  expect(screen.getByText(newSpace.nameMissing)).toBeTruthy();
  expect(document.activeElement).toBe(name);
  expect(server.received).toEqual([]);
});

test.each([
  [ApiErrorCode.ValidationError, 422, newSpace.nameInvalid],
  [
    ApiErrorCode.InternalError,
    500,
    SHARED_STRINGS.failedChange.other.explanation,
  ],
])("%s is explained and the name stays", async (code, status, text) => {
  server.createAnswer = () =>
    Response.json({ code, message: "for developers", details: [] }, { status });
  await open(workspacePaths(PERSONAL.id).home);
  const name = await openForm();
  create("Invented Lab");

  expect(await screen.findByText(text)).toBeTruthy();
  expect(name.value).toBe("Invented Lab");
  expect(currentPath()).toBe(workspacePaths(PERSONAL.id).home);
});

test("closing the form returns to the button, also while the workspace is being created", async () => {
  let letAnswer: () => void = () => undefined;
  const isAllowed = new Promise<void>((resolve) => {
    letAnswer = resolve;
  });
  const created: Workspace = {
    ...GROUP,
    id: CREATED_ID,
    name: "Invented Lab",
    role: "owner",
  };
  server.createAnswer = async () => {
    await isAllowed;
    server.workspaces = [...server.workspaces, created];

    return Response.json(created, { status: 201 });
  };
  await open(workspacePaths(PERSONAL.id).home);
  await openForm();
  create("Invented Lab");
  await waitFor(() => {
    expect(screen.queryByRole("button", { name: newSpace.cancel })).toBeNull();
  });
  fireEvent.keyDown(screen.getByLabelText(newSpace.name), { key: "Escape" });
  const switcher = await findSwitcher(PERSONAL_TEXT);
  await waitFor(() => {
    expect(document.activeElement).toBe(switcher);
  });

  letAnswer();

  const menu = await openMenu(PERSONAL_TEXT);
  expect(
    await menu.findByRole("menuitem", { name: /Invented Lab/ }),
  ).toBeTruthy();
  expect(currentPath()).toBe(workspacePaths(PERSONAL.id).home);
});

test("after a lost answer the menu shows whether the workspace was saved", async () => {
  server.createAnswer = () => {
    server.workspaces = [
      ...server.workspaces,
      { ...GROUP, id: CREATED_ID, name: "Invented Lab" },
    ];

    throw new TypeError("Failed to fetch");
  };
  await open(workspacePaths(PERSONAL.id).home);
  await openForm();
  create("Invented Lab");
  await screen.findByText(SHARED_STRINGS.failedChange.lostConnection.title);
  fireEvent.click(screen.getByRole("button", { name: newSpace.cancel }));
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
  });

  const menu = await openMenu(PERSONAL_TEXT);
  expect(
    await menu.findByRole("menuitem", { name: /Invented Lab/ }),
  ).toBeTruthy();
});

test("the form closes when Back changes the page behind it", async () => {
  await open(workspacePaths(GROUP.id).series);
  await findSwitcher("Invented Group");
  await act(() => router.navigate(workspacePaths(PERSONAL.id).home));
  await openForm();

  await act(() => router.navigate(-1));

  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
  });
});
