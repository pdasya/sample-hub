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

import { SERIES_STRINGS as STRINGS } from "@pages/series/config/strings";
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

const WORKSPACE: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_edit: true,
  can_manage: false,
};
const ME = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
};
const X = "00000000-0000-0000-0000-0000000000d1";
const T_ANN = "00000000-0000-0000-0000-0000000000d2";

const step = (
  id: string,
  name: string,
  rest: Partial<Schema<"SeriesStepSummary">> = {},
): Schema<"SeriesStepSummary"> => ({
  id,
  step_type_id: id,
  name,
  done_on: "synthesis",
  is_optional: false,
  is_hidden: false,
  required_step_ids: [],
  ...rest,
});

const WEIGHING = step("00000000-0000-0000-0000-0000000000e1", "Weighing");
const HIDDEN = step("00000000-0000-0000-0000-0000000000e2", "SEM", {
  is_hidden: true,
});
const XRD = step("00000000-0000-0000-0000-0000000000e3", "XRD", {
  is_optional: true,
});

const SERIES: Schema<"SeriesSummary"> = {
  id: "00000000-0000-0000-0000-0000000000c1",
  name: "Invented crystals",
  formula: "Na1-xKxCl",
  owner: { account_id: ME.id, name: ME.name },
  parameters: [
    { id: X, name: "x", quantity: "number", unit: "1", value_count: 2 },
    {
      id: T_ANN,
      name: "T_ann",
      quantity: "temperature",
      unit: "°C",
      value_count: 1,
    },
  ],
  steps: [WEIGHING, HIDDEN, XRD],
  group_access: "view",
  version: 1,
  can_edit: true,
  can_manage: false,
};

const sample = (
  number: number,
  statuses: Schema<"CellStatus">[],
  rest: Partial<Schema<"MatrixSampleSummary">> = {},
): Schema<"MatrixSampleSummary"> => ({
  id: `00000000-0000-0000-0000-0000000000f${String(number)}`,
  label: `INVENTED-0${String(number)}`,
  composition: null,
  drop_reason: null,
  values: [{ parameter_id: X, value: "0.10" }],
  completion: { done: 0, total: 1, percent: 0 },
  cells: statuses.map((status) => ({ status, waits_for: null })),
  ...rest,
});

// The percentages differ from what the cells give, because the web app must not work them out.
const MATRIX: Schema<"SeriesMatrix"> = {
  series: SERIES,
  completion: { done: 41, total: 100, percent: 41 },
  steps: [
    { id: WEIGHING.id, completion: { done: 77, total: 100, percent: 77 } },
    { id: XRD.id, completion: { done: 0, total: 0, percent: null } },
  ],
  samples: [
    sample(1, ["done", "skipped"], {
      values: [
        { parameter_id: T_ANN, value: "400" },
        { parameter_id: X, value: "0.10" },
      ],
    }),
    sample(2, ["redo", "to_do"]),
    sample(3, ["in_progress", "to_do"], {
      drop_reason: "Invented: the crystals cracked",
      completion: null,
    }),
  ],
};

/** Stands in for the API. Without `matrix`, the series cannot be opened. */
const server = { matrix: undefined as Schema<"SeriesMatrix"> | undefined };

const answer = (request: Request) => {
  const { pathname } = new URL(request.url);

  if (pathname === "/api/workspaces") {
    return Promise.resolve(Response.json([WORKSPACE]));
  }

  if (pathname.endsWith("/series")) {
    return Promise.resolve(Response.json([SERIES]));
  }

  if (!pathname.endsWith(`/series/${SERIES.id}/matrix`)) {
    return Promise.resolve(Response.json(ME));
  }

  return Promise.resolve(
    server.matrix === undefined
      ? Response.json(
          {
            code: ApiErrorCode.NotFound,
            message: "for developers",
            details: [],
          },
          { status: 404 },
        )
      : Response.json(server.matrix),
  );
};

beforeEach(() => {
  server.matrix = MATRIX;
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

const paths = workspacePaths(WORKSPACE.id);

const open = async (path: string = paths.oneSeries(SERIES.id)) => {
  await router.navigate(path);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
};

const findRow = async (label: string) => {
  const header = await screen.findByRole("rowheader", {
    name: new RegExp(`^${label}`, "u"),
  });

  return within(header.closest("tr") ?? header);
};

const cellTexts = (row: Awaited<ReturnType<typeof findRow>>) =>
  row.getAllByRole("cell").map((cell) => {
    const mark = within(cell).queryByRole("img");

    return mark === null
      ? within(cell).getByText(/\w/u).textContent
      : mark.getAttribute("aria-label");
  });

test("a card of the list opens the matrix of its series", async () => {
  await open(paths.series);
  fireEvent.click(await screen.findByRole("link", { name: SERIES.name }));

  expect(
    await screen.findByRole("heading", { name: SERIES.name, level: 1 }),
  ).toBeTruthy();
  expect(await findRow("INVENTED-01")).toBeTruthy();
});

test("each sample has its values under the right parameter and a status for each step", async () => {
  await open();
  const { statuses, unknownValue } = STRINGS;

  expect(cellTexts(await findRow("INVENTED-01"))).toEqual([
    "0.10",
    "400",
    statuses.done,
    statuses.skipped,
  ]);
  expect(cellTexts(await findRow("INVENTED-02"))).toEqual([
    "0.10",
    unknownValue,
    statuses.redo,
    statuses.to_do,
  ]);
});

test("the columns name the unit and the percentage from the API, without hidden steps", async () => {
  await open();
  await findRow("INVENTED-01");
  const headers = screen
    .getAllByRole("columnheader")
    .map(({ textContent }) => textContent);

  expect(headers).toHaveLength(5);
  expect(headers.slice(0, 3)).toEqual([STRINGS.sample, "x", "T_ann, °C"]);
  expect(headers[3]).toBe(
    `${WEIGHING.name}${STRINGS.percent(77)} ${STRINGS.done}`,
  );
  expect(headers[4]).toContain(`${XRD.name}${STRINGS.optional}`);
  expect(headers[4]).toContain(STRINGS.noPercent);
  expect(
    screen.getByText(
      [
        STRINGS.sampleCount(3),
        STRINGS.droppedCount(1),
        STRINGS.percentDone(41),
      ].join(" · "),
    ),
  ).toBeTruthy();
});

test("a dropped sample stays in the matrix with its reason", async () => {
  await open();

  const row = await findRow("INVENTED-03");
  expect(row.getByRole("rowheader").textContent).toContain(
    `${STRINGS.dropped}: Invented: the crystals cracked`,
  );
  expect(
    row.getByRole("img", { name: STRINGS.statuses.in_progress }),
  ).toBeTruthy();
});

test("a series without samples says so", async () => {
  server.matrix = { ...MATRIX, samples: [] };
  await open();

  expect(await screen.findByText(STRINGS.noSamples.title)).toBeTruthy();
  expect(screen.queryByRole("table")).toBeNull();
});

test("a series without steps still shows its samples", async () => {
  server.matrix = {
    ...MATRIX,
    steps: [],
    samples: MATRIX.samples.map((one) => ({ ...one, cells: [] })),
  };
  await open();

  expect(await screen.findByText(STRINGS.noSteps)).toBeTruthy();
  expect(await findRow("INVENTED-01")).toBeTruthy();
});

test("a series that the person cannot open looks like a missing one", async () => {
  server.matrix = undefined;
  await open();

  expect(
    await screen.findByText(SHARED_STRINGS.states.noAccess.title),
  ).toBeTruthy();
});
