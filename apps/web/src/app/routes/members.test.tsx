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

type Workspace = Schema<"WorkspaceSummary">;
type Member = Schema<"WorkspaceMemberSummary">;
type Invitation = Schema<"OpenInvitation">;

const { invite, invitations, confirm, done, lastOwner } = MEMBERS_STRINGS;
const { roles, failedChange } = SHARED_STRINGS;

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
  role: "owner",
  can_edit: true,
  can_manage: true,
};
const ME: Member = {
  account_id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
  role: "owner",
  version: 1,
};
const COLLEAGUE: Member = {
  account_id: "00000000-0000-0000-0000-000000000002",
  name: "Invented Colleague",
  email: "colleague@example.com",
  role: "viewer",
  version: 3,
};
const INVITED: Invitation = {
  id: "00000000-0000-0000-0000-0000000000b1",
  email: "guest@example.com",
  role: "editor",
  invited_by_name: ME.name,
  created_at: "2026-12-26T12:00:00Z",
  expires_at: "2027-01-02T12:00:00Z",
  has_expired: false,
  email_sent_at: "2026-12-26T12:00:01Z",
};
const API_PATH = `/api/workspaces/${GROUP.id}`;
const COLLEAGUE_PATH = `${API_PATH}/members/${COLLEAGUE.account_id}`;
const MY_PATH = `${API_PATH}/members/${ME.account_id}`;

/** Stands in for the API. `refusal` is its answer to the next changes. */
const server = {
  workspaces: [] as Workspace[],
  members: [] as Member[],
  invitations: [] as Invitation[],
  refusal: undefined as (() => Response) | undefined,
  isSignedOut: false,
  received: [] as { method: string; path: string; body: unknown }[],
};

const refusalOf = (status: number, code: ApiErrorCode) =>
  Response.json({ code, message: "for developers", details: [] }, { status });

const read = (path: string) => {
  switch (path) {
    case "/api/workspaces":
      return server.workspaces;
    case `${API_PATH}/members`:
      return server.members;
    case `${API_PATH}/invitations`:
      return server.invitations;
    default:
      return { id: ME.account_id, name: ME.name, email: ME.email };
  }
};

const changeMember = (path: string, body: unknown) => {
  const isChanged = ({ account_id: id }: Member) => path.endsWith(id);
  const isMine = isChanged(ME);

  if (body === undefined) {
    server.members = server.members.filter((member) => !isChanged(member));
    server.workspaces = isMine ? [PERSONAL] : server.workspaces;

    return;
  }
  const { role } = body as Schema<"RoleChange">;
  server.members = server.members.map((member) =>
    isChanged(member)
      ? { ...member, role, version: member.version + 1 }
      : member,
  );
  server.workspaces = isMine
    ? [PERSONAL, { ...GROUP, role, can_manage: false }]
    : server.workspaces;
};

const answer = async (request: Request): Promise<Response> => {
  const { method } = request;
  const path = new URL(request.url).pathname;

  if (server.isSignedOut) {
    return refusalOf(401, ApiErrorCode.NotSignedIn);
  }

  if (method === "GET") {
    return Response.json(read(path));
  }
  const text = await request.text();
  const body: unknown = text === "" ? undefined : JSON.parse(text);
  server.received.push({ method, path, body });

  if (server.refusal !== undefined) {
    return server.refusal();
  }

  if (method === "POST") {
    const created: Invitation = {
      ...INVITED,
      ...(body as Schema<"NewInvitation">),
      id: "00000000-0000-0000-0000-0000000000b2",
      email_sent_at: null,
    };
    server.invitations = [
      ...server.invitations.filter(({ email }) => email !== created.email),
      created,
    ];

    return Response.json(created, { status: 201 });
  }

  if (path.includes("/invitations/")) {
    server.invitations = [];
  } else {
    changeMember(path, body);
  }

  return new Response(null, { status: 204 });
};

const refuse = (status: number, code: ApiErrorCode) => {
  server.refusal = () => refusalOf(status, code);
};

beforeEach(() => {
  Object.assign(server, {
    workspaces: [PERSONAL, GROUP],
    members: [ME, COLLEAGUE],
    invitations: [INVITED],
    refusal: undefined,
    isSignedOut: false,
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

const open = async ({ id }: Workspace = GROUP) => {
  await router.navigate(workspacePaths(id).members);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: MEMBERS_STRINGS.title });
};

const click = async (name: string) => {
  fireEvent.click(await screen.findByRole("button", { name }));
};

const findRoleSelect = (name: string) =>
  screen.findByRole("combobox", { name: MEMBERS_STRINGS.roleOf(name) });

const chooseRole = async (name: string, role: Schema<"Role">) => {
  const select = await findRoleSelect(name);
  select.focus();
  fireEvent.keyDown(select, { key: "Enter" });
  const option = await screen.findByRole("option", { name: roles[role] });
  option.focus();
  fireEvent.keyDown(option, { key: "Enter" });
};

const fillInvitation = async (email: string) => {
  await click(invite.open);
  fireEvent.change(await screen.findByLabelText(invite.email), {
    target: { value: email },
  });
  await click(invite.submit);
};

/** What was done is shown and has the focus. */
const expectNotice = async (text: string) => {
  const notice = await screen.findByText(text);
  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(screen.queryByRole("alertdialog")).toBeNull();
    expect(document.activeElement?.contains(notice)).toBe(true);
    expect(document.activeElement).not.toBe(document.body);
  });
};

test.each(["editor", "viewer"] as const)(
  "an %s sees the lists but no buttons that change them",
  async (role) => {
    server.workspaces = [PERSONAL, { ...GROUP, role, can_manage: false }];
    server.members = [
      { ...COLLEAGUE, role: "owner" },
      { ...ME, role },
    ];
    await open();

    expect(await screen.findByText(COLLEAGUE.email)).toBeTruthy();
    expect(screen.getByText(INVITED.email)).toBeTruthy();
    const page = within(screen.getByRole("main"));
    expect(page.queryAllByRole("button")).toEqual([]);
    expect(page.queryAllByRole("combobox")).toEqual([]);
  },
);

test("a personal space explains why it has no members", async () => {
  await open(PERSONAL);

  expect(screen.getByText(MEMBERS_STRINGS.personal.title)).toBeTruthy();
  expect(screen.queryByRole("button", { name: invite.open })).toBeNull();
});

test("an owner changes a role, with the version that was shown", async () => {
  await open();
  await chooseRole(COLLEAGUE.name, "editor");

  await waitFor(() => {
    expect(server.received).toEqual([
      {
        method: "PATCH",
        path: COLLEAGUE_PATH,
        body: { role: "editor", version: COLLEAGUE.version },
      },
    ]);
  });
  await waitFor(async () => {
    const select = await findRoleSelect(COLLEAGUE.name);
    expect(select.getAttribute("aria-busy")).toBe("false");
    expect(select.textContent).toBe(roles.editor);
  });
});

test("a role that someone else changed is loaded before the next try", async () => {
  await open();
  await findRoleSelect(COLLEAGUE.name);
  server.members = [ME, { ...COLLEAGUE, role: "editor", version: 4 }];
  refuse(409, ApiErrorCode.EditConflict);
  await chooseRole(COLLEAGUE.name, "owner");

  await screen.findByText(failedChange.editConflict.title);
  await click(failedChange.editConflict.reload);

  await waitFor(async () => {
    const select = await findRoleSelect(COLLEAGUE.name);
    expect(select.textContent).toBe(roles.editor);
    expect(document.activeElement).toBe(select);
  });
  expect(screen.queryByText(failedChange.editConflict.title)).toBeNull();
});

test("someone who is no owner any more loses the buttons and sees why", async () => {
  await open();
  await findRoleSelect(COLLEAGUE.name);
  server.workspaces = [
    PERSONAL,
    { ...GROUP, role: "viewer", can_manage: false },
  ];
  refuse(403, ApiErrorCode.Forbidden);
  await chooseRole(COLLEAGUE.name, "editor");

  await waitFor(() => {
    expect(screen.queryAllByRole("combobox")).toEqual([]);
  });
  expect(screen.getByText(failedChange.forbidden.title)).toBeTruthy();
});

test("removing a person asks first and names them", async () => {
  await open();
  await click(MEMBERS_STRINGS.removeNamed(COLLEAGUE.name));
  const dialog = await screen.findByRole("alertdialog", {
    name: confirm.remove.title,
  });
  expect(dialog.textContent).toContain(COLLEAGUE.email);
  expect(server.received).toEqual([]);

  await click(confirm.remove.submit);

  await expectNotice(done.removed);
  expect(server.received).toEqual([
    { method: "DELETE", path: COLLEAGUE_PATH, body: undefined },
  ]);
  expect(screen.queryByText(COLLEAGUE.email)).toBeNull();
});

test("cancelling returns to the button and changes nothing", async () => {
  await open();
  await click(MEMBERS_STRINGS.removeNamed(COLLEAGUE.name));
  await screen.findByRole("alertdialog");
  await click(MEMBERS_STRINGS.cancel);

  await waitFor(() => {
    expect(document.activeElement).toBe(
      screen.getByRole("button", {
        name: MEMBERS_STRINGS.removeNamed(COLLEAGUE.name),
      }),
    );
  });
  expect(server.received).toEqual([]);
});

test("the last owner keeps the role", async () => {
  await open();
  await chooseRole(ME.name, "viewer");
  await screen.findByRole("alertdialog", { name: confirm.ownRole.title });
  expect(server.received).toEqual([]);
  refuse(409, ApiErrorCode.LastOwner);
  await click(confirm.ownRole.submit);

  expect(await screen.findByText(lastOwner.title)).toBeTruthy();
  await click(MEMBERS_STRINGS.cancel);
  expect((await findRoleSelect(ME.name)).textContent).toBe(roles.owner);
});

test("an owner who gives up the role stays as a member without the buttons", async () => {
  await open();
  await chooseRole(ME.name, "editor");
  await click(confirm.ownRole.submit);

  await expectNotice(done.ownRole);
  expect(server.received).toEqual([
    { method: "PATCH", path: MY_PATH, body: { role: "editor", version: 1 } },
  ]);
  expect(screen.queryAllByRole("combobox")).toEqual([]);
});

test("whoever leaves a space is taken to their personal one", async () => {
  await open();
  await click(MEMBERS_STRINGS.leave);
  const dialog = await screen.findByRole("alertdialog", {
    name: confirm.leave.title,
  });
  fireEvent.click(
    within(dialog).getByRole("button", { name: confirm.leave.submit }),
  );

  await waitFor(() => {
    expect(router.state.location.pathname).toBe(
      workspacePaths(PERSONAL.id).home,
    );
  });
  expect(server.received).toEqual([
    { method: "DELETE", path: MY_PATH, body: undefined },
  ]);
});

test("an owner invites someone, by default as a viewer", async () => {
  await open();
  await fillInvitation(" new@example.com ");

  await expectNotice(done.invited("new@example.com"));
  expect(server.received).toEqual([
    {
      method: "POST",
      path: `${API_PATH}/invitations`,
      body: { email: "new@example.com", role: "viewer" },
    },
  ]);
  expect(screen.getByText("new@example.com")).toBeTruthy();
  expect(screen.getByText(invitations.notSent)).toBeTruthy();
});

test("a wrong address is not sent, and the message goes once it is right", async () => {
  await open();
  await fillInvitation("new");
  const field = screen.getByLabelText(invite.email);

  expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
  expect(document.activeElement).toBe(field);
  expect(server.received).toEqual([]);

  fireEvent.change(field, { target: { value: "new@example.com" } });
  expect(screen.queryByText(SHARED_STRINGS.emailInvalid)).toBeNull();
});

test.each([
  [409, ApiErrorCode.AlreadyMember, invite.alreadyMember.explanation],
  [422, ApiErrorCode.ValidationError, SHARED_STRINGS.emailInvalid],
  [429, ApiErrorCode.TooManyInvitations, invite.tooMany.title],
  [429, ApiErrorCode.TooManyAttempts, SHARED_STRINGS.tooManyEmails.title],
  [500, ApiErrorCode.InternalError, failedChange.other.title],
])("a refused invitation is explained (%i %s)", async (status, code, text) => {
  await open();
  refuse(status, code);
  await fillInvitation("new@example.com");

  expect(await screen.findByText(text)).toBeTruthy();
  expect(screen.getByLabelText<HTMLInputElement>(invite.email).value).toBe(
    "new@example.com",
  );
});

test("an expired invitation is sent again with the same role", async () => {
  server.invitations = [{ ...INVITED, has_expired: true }];
  await open();
  expect(await screen.findByText(invitations.expired)).toBeTruthy();
  await click(invitations.sendAgainTo(INVITED.email));

  await expectNotice(done.invited(INVITED.email));
  expect(server.received[0]?.body).toEqual({
    email: INVITED.email,
    role: INVITED.role,
  });
  expect(screen.queryByText(invitations.expired)).toBeNull();
});

test("an owner withdraws an invitation", async () => {
  await open();
  await click(invitations.withdrawFrom(INVITED.email));

  await expectNotice(done.withdrawn(INVITED.email));
  expect(server.received).toEqual([
    {
      method: "DELETE",
      path: `${API_PATH}/invitations/${INVITED.id}`,
      body: undefined,
    },
  ]);
  expect(await screen.findByText(invitations.none)).toBeTruthy();
});

test("a change without a session keeps the screen and the typed address", async () => {
  await open();
  await screen.findByText(INVITED.email);
  server.isSignedOut = true;
  await fillInvitation("new@example.com");

  await screen.findByText(failedChange.notSignedIn.title);
  // Time for a wrong reload of the lists, which would lead to the sign-in screen.
  await act(() => new Promise((resolve) => setTimeout(resolve, 50)));
  expect(router.state.location.pathname).toBe(workspacePaths(GROUP.id).members);
  expect(screen.getByLabelText<HTMLInputElement>(invite.email).value).toBe(
    "new@example.com",
  );
});

test("the form stays open for someone who may not invite any more", async () => {
  await open();
  await screen.findByText(INVITED.email);
  server.workspaces = [
    PERSONAL,
    { ...GROUP, role: "viewer", can_manage: false },
  ];
  refuse(403, ApiErrorCode.Forbidden);
  await fillInvitation("new@example.com");

  await screen.findByText(failedChange.forbidden.title);
  await waitFor(() => {
    expect(screen.queryAllByRole("combobox", { hidden: true })).toEqual([]);
  });
  expect(screen.getByText(failedChange.forbidden.title)).toBeTruthy();
  await click(MEMBERS_STRINGS.cancel);
  await waitFor(() => {
    expect(document.activeElement).toBe(
      screen.getByRole("heading", { name: MEMBERS_STRINGS.title }),
    );
  });
});

test.each([
  [
    "withdrawing",
    invitations.withdrawFrom(INVITED.email),
    404,
    ApiErrorCode.NotFound,
    failedChange.notFound.title,
  ],
  [
    "sending again",
    invitations.sendAgainTo(INVITED.email),
    409,
    ApiErrorCode.AlreadyMember,
    invite.alreadyMember.title,
  ],
])(
  "%s an invitation that was just accepted says so after its row is gone",
  async (_, button, status, code, text) => {
    await open();
    await screen.findByText(INVITED.email);
    server.invitations = [];
    refuse(status, code);
    await click(button);

    expect(await screen.findByText(invitations.none)).toBeTruthy();
    const failure = screen.getByRole("group", { name: INVITED.email });
    expect(within(failure).getByText(text)).toBeTruthy();
    await waitFor(() => {
      expect(document.activeElement).toBe(failure);
    });
  },
);

test("hovering over a role shows what it allows", async () => {
  await open();
  const select = await findRoleSelect(COLLEAGUE.name);
  const icon = select.querySelector("svg")?.parentElement;
  fireEvent.pointerMove(icon as HTMLElement, { pointerType: "mouse" });

  const hint = await screen.findByRole("tooltip");
  expect(hint.textContent).toBe(MEMBERS_STRINGS.roleAccess.viewer);
});
