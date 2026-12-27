import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { SERIES_STRINGS } from "@pages/series/config/strings";
import { ApiErrorCode, createQueryClient, type Schema } from "@shared/api";
import { SHARED_STRINGS, workspacePaths } from "@shared/config";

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

type Member = Schema<"SeriesMemberSummary">;

const STRINGS = SERIES_STRINGS.access;
const { roles, failedChange } = SHARED_STRINGS;

const WORKSPACE: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: false,
  name: "Invented Group",
  version: 1,
  role: "editor",
  can_edit: true,
  can_manage: false,
};
const ME: Member = {
  account_id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
  role: "owner",
  direct_role: "owner",
  group_role: "viewer",
};
const COLLEAGUE: Member = {
  account_id: "00000000-0000-0000-0000-000000000002",
  name: "Invented Colleague",
  email: "colleague@example.com",
  role: "viewer",
  direct_role: null,
  group_role: "viewer",
};
const HELPER: Member = {
  account_id: "00000000-0000-0000-0000-000000000003",
  name: "Invented Helper",
  email: "helper@example.com",
  role: "editor",
  direct_role: "editor",
  group_role: "viewer",
};
const SERIES: Schema<"SeriesSummary"> = {
  id: "00000000-0000-0000-0000-0000000000c1",
  name: "Invented crystals",
  formula: null,
  owner: { account_id: ME.account_id, name: ME.name },
  parameters: [],
  steps: [],
  group_access: "view",
  version: 7,
  can_edit: true,
  can_manage: true,
};
const SERIES_PATH = `/api/workspaces/${WORKSPACE.id}/series/${SERIES.id}`;
const COLLEAGUE_PATH = `${SERIES_PATH}/members/${COLLEAGUE.account_id}`;
const HELPER_PATH = `${SERIES_PATH}/members/${HELPER.account_id}`;

/** Stands in for the API. `refusal` is its answer to the next changes. */
const server = {
  workspace: WORKSPACE,
  series: SERIES,
  members: [] as Member[],
  refusal: undefined as (() => Response) | undefined,
  isListFailing: false,
  received: [] as { method: string; path: string; body: unknown }[],
};

const read = (path: string) => {
  switch (path) {
    case "/api/workspaces":
      return [server.workspace];
    case `${SERIES_PATH}/matrix`:
      return {
        series: server.series,
        completion: { done: 0, total: 0, percent: null },
        steps: [],
        samples: [],
      } satisfies Schema<"SeriesMatrix">;
    case `${SERIES_PATH}/members`:
      return server.members;
    default:
      return { id: ME.account_id, name: ME.name, email: ME.email };
  }
};

const answer = async (request: Request): Promise<Response> => {
  const { method } = request;
  const path = new URL(request.url).pathname;

  if (server.isListFailing && path.endsWith("/members")) {
    return Response.json(
      { code: ApiErrorCode.InternalError, message: "", details: [] },
      { status: 500 },
    );
  }

  if (method === "GET") {
    return Response.json(read(path));
  }
  const text = await request.text();
  const body: unknown = text === "" ? undefined : JSON.parse(text);
  server.received.push({ method, path, body });

  // No answer is faster than the focus returning from the menu to its select.
  await new Promise((resolve) => setTimeout(resolve));

  if (server.refusal !== undefined) {
    return server.refusal();
  }

  if (method === "PATCH") {
    const { group_access: groupAccess } = body as Schema<"GroupAccessChange">;
    server.series = { ...server.series, group_access: groupAccess, version: 8 };

    return Response.json(server.series);
  }
  const role =
    body === undefined ? null : (body as Schema<"SeriesRoleChange">).role;
  server.members = server.members.map((member) =>
    path.endsWith(member.account_id)
      ? { ...member, role: role ?? member.group_role, direct_role: role }
      : member,
  );

  return new Response(null, { status: 204 });
};

const refuse = (status: number, code: ApiErrorCode) => {
  server.refusal = () =>
    Response.json({ code, message: "for developers", details: [] }, { status });
};

beforeEach(() => {
  Object.assign(server, {
    workspace: WORKSPACE,
    series: SERIES,
    members: [COLLEAGUE, HELPER, ME],
    refusal: undefined,
    isListFailing: false,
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

const openPage = async () => {
  await router.navigate(workspacePaths(WORKSPACE.id).oneSeries(SERIES.id));
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: SERIES.name, level: 1 });
};

const openDialog = async () => {
  await openPage();
  fireEvent.click(await screen.findByRole("button", { name: STRINGS.open }));
  await screen.findByText(COLLEAGUE.email);
};

const findRow = async ({ email }: Member) => {
  const row = (await screen.findByText(email)).closest("li");

  return row?.textContent;
};

const findSelect = (name: string) => screen.findByRole("combobox", { name });

const choose = async (name: string, optionName: string) => {
  const select = await findSelect(name);
  select.focus();
  fireEvent.keyDown(select, { key: "Enter" });
  const option = await screen.findByRole("option", { name: optionName });
  option.focus();
  fireEvent.keyDown(option, { key: "Enter" });
};

const findQuestion = (level: keyof typeof STRINGS.narrow) =>
  screen.findByRole("alertdialog", { name: STRINGS.narrow[level].title });

const submit = async (level: keyof typeof STRINGS.narrow) => {
  const button = await screen.findByRole("button", {
    name: STRINGS.narrow[level].submit,
  });
  await waitFor(() => {
    expect(button.getAttribute("aria-disabled")).toBe("false");
  });
  fireEvent.click(button);
};

test("each person has their role and where it comes from", async () => {
  server.members = [
    COLLEAGUE,
    HELPER,
    {
      ...HELPER,
      account_id: "4",
      email: "both@example.com",
      role: "viewer",
      direct_role: "viewer",
    },
    {
      ...HELPER,
      account_id: "5",
      email: "group@example.com",
      direct_role: "viewer",
      group_role: "editor",
    },
    {
      ...COLLEAGUE,
      account_id: "6",
      email: "outside@example.com",
      role: null,
      group_role: null,
    },
    ME,
  ];
  await openDialog();
  const of = (email: string) => findRow({ ...ME, email });

  expect(await findRow(COLLEAGUE)).toContain(
    `${roles.viewer} · ${STRINGS.throughGroup}`,
  );
  expect(await findRow(HELPER)).toContain(
    `${roles.editor} · ${STRINGS.directAndGroup(roles.viewer)}`,
  );
  expect(await of("both@example.com")).toContain(
    `${roles.viewer} · ${STRINGS.both}`,
  );
  expect(await of("group@example.com")).toContain(
    `${roles.editor} · ${STRINGS.groupAndDirect(roles.viewer)}`,
  );
  expect(await of("outside@example.com")).toContain(STRINGS.noAccess);
  expect(await findRow(ME)).toContain(roles.owner);
  // The role of the owner cannot change.
  expect(
    screen.queryByRole("combobox", { name: STRINGS.roleOf(ME.name) }),
  ).toBeNull();
});

test("someone who does not own the series sees the access but cannot change it", async () => {
  server.series = { ...SERIES, can_manage: false };
  await openDialog();

  expect(screen.getByText(STRINGS.asksOwner(ME.name))).toBeTruthy();
  expect(screen.queryAllByRole("combobox")).toEqual([]);
});

test("a series whose owner has left the space says so", async () => {
  server.series = { ...SERIES, can_manage: false };
  server.members = [COLLEAGUE];
  await openDialog();

  expect(
    screen.getByText(
      `${STRINGS.ownerAway(ME.name)} ${STRINGS.spaceOwnersEdit}`,
    ),
  ).toBeTruthy();
});

test("a personal space has nobody to share a series with", async () => {
  server.workspace = { ...WORKSPACE, is_personal: true, name: null };
  await openPage();

  expect(screen.queryByRole("button", { name: STRINGS.open })).toBeNull();
});

test("the owner gives a role and takes one away, with the role that was shown", async () => {
  await openDialog();
  await choose(STRINGS.roleOf(COLLEAGUE.name), roles.editor);
  await waitFor(async () => {
    expect(await findRow(COLLEAGUE)).toContain(
      `${roles.editor} · ${STRINGS.directAndGroup(roles.viewer)}`,
    );
  });
  await choose(STRINGS.roleOf(HELPER.name), STRINGS.noRole);
  await waitFor(async () => {
    expect(await findRow(HELPER)).toContain(
      `${roles.viewer} · ${STRINGS.throughGroup}`,
    );
  });

  expect(server.received).toEqual([
    {
      method: "PUT",
      path: COLLEAGUE_PATH,
      body: { role: "editor", previous_role: null },
    },
    { method: "DELETE", path: HELPER_PATH, body: undefined },
  ]);
});

test("closing a series first names those who lose access, also who has just joined", async () => {
  await openDialog();
  const joined = {
    ...COLLEAGUE,
    account_id: "00000000-0000-0000-0000-000000000004",
    email: "joined@example.com",
  };
  server.members = [...server.members, joined];
  await choose(STRINGS.group, STRINGS.groupAccess.none.name);

  const question = await findQuestion("none");
  await within(question).findByText(joined.email);
  expect(within(question).getByText(STRINGS.loseAccess(2))).toBeTruthy();
  expect(within(question).getByText(COLLEAGUE.email)).toBeTruthy();
  expect(within(question).queryByText(HELPER.email)).toBeNull();
  expect(within(question).queryByText(ME.email)).toBeNull();
  expect(server.received).toEqual([]);

  await submit("none");

  await waitFor(async () => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
    const select = await findSelect(STRINGS.group);
    expect(select.textContent).toBe(STRINGS.groupAccess.none.name);
    expect(document.activeElement).toBe(select);
  });
  expect(server.received).toEqual([
    {
      method: "PATCH",
      path: `${SERIES_PATH}/access`,
      body: { group_access: "none", version: SERIES.version },
    },
  ]);
});

test("a series is not closed while the names could not be loaded again", async () => {
  await openDialog();
  server.isListFailing = true;
  await choose(STRINGS.group, STRINGS.groupAccess.none.name);

  const question = await findQuestion("none");
  await within(question).findByText(STRINGS.outdated.title);
  const button = within(question).getByRole("button", {
    name: STRINGS.narrow.none.submit,
  });
  expect(button.getAttribute("aria-disabled")).toBe("true");
  fireEvent.click(button);
  expect(server.received).toEqual([]);

  server.isListFailing = false;
  fireEvent.click(
    within(question).getByRole("button", { name: STRINGS.outdated.retry }),
  );
  await submit("none");
  await waitFor(() => {
    expect(server.received).toHaveLength(1);
  });
});

test("the question is answered for the version that was shown", async () => {
  server.series = { ...SERIES, group_access: "edit" };
  await openDialog();
  // Closed in another tab.
  server.series = { ...SERIES, group_access: "none", version: 8 };
  await choose(STRINGS.group, STRINGS.groupAccess.view.name);
  await findQuestion("view");
  await submit("view");

  await waitFor(() => {
    expect(server.received.map(({ body }) => body)).toEqual([
      { group_access: "view", version: SERIES.version },
    ]);
  });
});

test("the confirmed names stay until the question closes", async () => {
  await openDialog();
  await choose(STRINGS.group, STRINGS.groupAccess.none.name);
  const question = await findQuestion("none");
  const seen: string[] = [];
  const observer = new MutationObserver(() => {
    seen.push(question.textContent);
  });
  observer.observe(question, {
    childList: true,
    characterData: true,
    subtree: true,
  });
  await submit("none");
  // As the API answers after the change.
  server.members = [
    { ...COLLEAGUE, role: null, group_role: null },
    { ...HELPER, group_role: null },
    { ...ME, group_role: null },
  ];

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  observer.disconnect();
  expect(await findRow(COLLEAGUE)).toContain(STRINGS.noAccess);
  expect(seen).not.toEqual([]);
  expect(seen.join(" ")).not.toContain(STRINGS.nobodyLoses);
});

test("cancelling leaves the series open", async () => {
  await openDialog();
  await choose(STRINGS.group, STRINGS.groupAccess.none.name);
  await findQuestion("none");
  fireEvent.click(screen.getByRole("button", { name: STRINGS.cancel }));

  await waitFor(async () => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect((await findSelect(STRINGS.group)).textContent).toBe(
      STRINGS.groupAccess.view.name,
    );
  });
  expect(server.received).toEqual([]);
});

test("opening a series for more people asks nothing", async () => {
  await openDialog();
  await choose(STRINGS.group, STRINGS.groupAccess.edit.name);

  await waitFor(async () => {
    expect((await findSelect(STRINGS.group)).textContent).toBe(
      STRINGS.groupAccess.edit.name,
    );
    expect(server.received.map(({ body }) => body)).toEqual([
      { group_access: "edit", version: SERIES.version },
    ]);
  });
});

test("a role that was changed elsewhere is loaded before the next try", async () => {
  await openDialog();
  server.members = [{ ...COLLEAGUE, direct_role: "viewer" }, HELPER, ME];
  refuse(409, ApiErrorCode.EditConflict);
  await choose(STRINGS.roleOf(COLLEAGUE.name), roles.editor);

  const failure = await screen.findByRole("group", { name: COLLEAGUE.name });
  expect(document.activeElement).toBe(failure);
  fireEvent.click(
    within(failure).getByRole("button", {
      name: failedChange.editConflict.reload,
    }),
  );

  await waitFor(async () => {
    const select = await findSelect(STRINGS.roleOf(COLLEAGUE.name));
    expect(select.textContent).toBe(roles.viewer);
    expect(document.activeElement).toBe(select);
  });
  expect(screen.queryByText(failedChange.editConflict.title)).toBeNull();
});

test("a refused closing keeps the question open with the reason", async () => {
  await openDialog();
  refuse(500, ApiErrorCode.InternalError);
  await choose(STRINGS.group, STRINGS.groupAccess.none.name);
  await submit("none");

  const question = await findQuestion("none");
  expect(
    await within(question).findByText(failedChange.other.title),
  ).toBeTruthy();
  // Not a second time in the dialog behind it.
  expect(screen.getAllByText(failedChange.other.title)).toHaveLength(1);
});
