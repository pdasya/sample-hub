import { QueryClientProvider } from "@tanstack/react-query";
import {
  cleanup,
  fireEvent,
  render,
  screen,
  within,
} from "@testing-library/react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { SERIES_LIST_STRINGS as STRINGS } from "@pages/series-list/config/strings";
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
};
const ME = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
};
const MINE: Schema<"SeriesSummary"> = {
  id: "00000000-0000-0000-0000-0000000000c2",
  name: "Invented crystals",
  formula: "Bi2-xSbxTe3",
  owner: { account_id: ME.id, name: ME.name },
  parameters: [],
  steps: [],
  group_access: "view",
  version: 1,
  can_edit: true,
  can_manage: true,
};
const OF_A_COLLEAGUE: Schema<"SeriesSummary"> = {
  ...MINE,
  id: "00000000-0000-0000-0000-0000000000c1",
  name: "Invented mixtures",
  formula: null,
  owner: {
    account_id: "00000000-0000-0000-0000-000000000002",
    name: "Invented Colleague",
  },
  group_access: "none",
};

/** Stands in for the API. Without `series`, loading them fails. */
const server = { series: undefined as Schema<"SeriesSummary">[] | undefined };

const answer = (request: Request) => {
  const { pathname } = new URL(request.url);

  if (pathname === "/api/workspaces") {
    return Promise.resolve(Response.json([PERSONAL, GROUP]));
  }

  if (!pathname.endsWith("/series")) {
    return Promise.resolve(Response.json(ME));
  }

  return Promise.resolve(
    server.series === undefined
      ? Response.json(
          {
            code: ApiErrorCode.InternalError,
            message: "for developers",
            details: [],
          },
          { status: 500 },
        )
      : Response.json(server.series),
  );
};

beforeEach(() => {
  server.series = [MINE, OF_A_COLLEAGUE];
  vi.stubGlobal("fetch", vi.fn(answer));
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
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const open = async ({ id }: Schema<"WorkspaceSummary">) => {
  await router.navigate(workspacePaths(id).series);
  const queryClient = createQueryClient();
  queryClient.setDefaultOptions({ queries: { retry: false } });
  render(
    <QueryClientProvider client={queryClient}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: STRINGS.title, level: 1 });
};

const findCard = async (name: string) => {
  const heading = await screen.findByRole("heading", { name, level: 2 });

  return within(heading.closest("li") ?? heading);
};

test("a shared space shows each series with its formula, owner and access", async () => {
  await open(GROUP);

  const mine = await findCard(MINE.name);
  expect(mine.getByText("Bi2-xSbxTe3")).toBeTruthy();
  expect(mine.getByText(STRINGS.you)).toBeTruthy();
  expect(mine.getByText(STRINGS.groupAccess.view)).toBeTruthy();

  const other = await findCard(OF_A_COLLEAGUE.name);
  expect(other.getByText(STRINGS.noFormula)).toBeTruthy();
  expect(other.getByText(OF_A_COLLEAGUE.owner.name)).toBeTruthy();
  expect(other.getByText(STRINGS.groupAccess.none)).toBeTruthy();
});

test("the series stay in the order of the API", async () => {
  await open(GROUP);
  await findCard(MINE.name);

  expect(
    screen
      .getAllByRole("heading", { level: 2 })
      .map(({ textContent }) => textContent),
  ).toEqual([MINE.name, OF_A_COLLEAGUE.name]);
});

test("a personal space does not repeat the owner and the access", async () => {
  server.series = [MINE];
  await open(PERSONAL);

  const card = await findCard(MINE.name);
  expect(card.queryByText(STRINGS.you)).toBeNull();
  expect(card.queryByText(STRINGS.groupAccess.view)).toBeNull();
});

test.each([
  ["personal", PERSONAL, STRINGS.empty.title],
  ["shared", GROUP, STRINGS.emptyShared.title],
] as const)("an empty %s space says so", async (_, workspace, title) => {
  server.series = [];
  await open(workspace);

  expect(await screen.findByText(title)).toBeTruthy();
});

test("a list that did not load can be tried again", async () => {
  server.series = undefined;
  await open(GROUP);
  const retry = await screen.findByRole("button", {
    name: SHARED_STRINGS.states.error.retry,
  });

  server.series = [MINE];
  fireEvent.click(retry);

  expect(await findCard(MINE.name)).toBeTruthy();
});
