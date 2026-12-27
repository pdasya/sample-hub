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

const ANNEALING = step("00000000-0000-0000-0000-0000000000e4", "Annealing", {
  done_on: "crystal",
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

const attempt = (
  number: number,
  rest: Partial<Schema<"CellAttemptSummary">> = {},
): Schema<"CellAttemptSummary"> => ({
  id: `00000000-0000-0000-0000-00000000010${String(number)}`,
  state: "done",
  redo_reason: null,
  is_main: false,
  is_in_history: false,
  performed_by: "Invented Colleague",
  started_at: "2026-09-10T08:00:00Z",
  confirmed_by: ME.name,
  confirmed_at: "2026-09-12T14:00:00Z",
  ...rest,
});

const piece = (
  number: number,
  rest: Partial<Schema<"CellPieceSummary">> = {},
): Schema<"CellPieceSummary"> => ({
  id: `00000000-0000-0000-0000-00000000020${String(number)}`,
  label: `INVENTED-01-C${String(number)}`,
  cut_from: null,
  status: "to_do",
  decides_status: false,
  attempts: [],
  ...rest,
});

const CELL: Schema<"MatrixCellDetails"> = {
  status: "done",
  waits_for: null,
  synthesis: null,
  pieces: [],
  attempts: [],
};

/** Stands in for the API. Without `matrix`, the series cannot be opened. */
const server = {
  matrix: undefined as Schema<"SeriesMatrix"> | undefined,
  cell: CELL,
};

const answer = (request: Request) => {
  const { pathname } = new URL(request.url);

  if (pathname === "/api/workspaces") {
    return Promise.resolve(Response.json([WORKSPACE]));
  }

  if (/\/samples\/[^/]+\/steps\/[^/]+$/u.test(pathname)) {
    return Promise.resolve(Response.json(server.cell));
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
  server.cell = CELL;
  vi.stubGlobal("fetch", vi.fn(answer));
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
  // jsdom does not have it.
  Element.prototype.scrollIntoView = vi.fn();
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
  vi.restoreAllMocks();
  vi.unstubAllGlobals();
});

const paths = workspacePaths(WORKSPACE.id);

const open = async (path: string = paths.oneSeries(SERIES.id)) => {
  const client = createQueryClient();
  await router.navigate(path);
  render(
    <QueryClientProvider client={client}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );

  return client;
};

const findRow = async (label: string) => {
  const header = await screen.findByRole("rowheader", {
    name: new RegExp(`^${label}`, "u"),
  });

  return within(header.closest("tr") ?? header);
};

const cellTexts = (row: Awaited<ReturnType<typeof findRow>>) =>
  row
    .getAllByRole("cell")
    .map(
      (cell) =>
        within(cell).queryByRole("button")?.getAttribute("aria-label") ??
        within(cell).getByText(/\w/u).textContent,
    );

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
  const { statuses, unknownValue, cell } = STRINGS;

  expect(cellTexts(await findRow("INVENTED-01"))).toEqual([
    "0.10",
    "400",
    cell.open("INVENTED-01", WEIGHING.name, statuses.done),
    cell.open("INVENTED-01", XRD.name, statuses.skipped),
  ]);
  expect(cellTexts(await findRow("INVENTED-02"))).toEqual([
    "0.10",
    unknownValue,
    cell.open("INVENTED-02", WEIGHING.name, statuses.redo),
    cell.open("INVENTED-02", XRD.name, statuses.to_do),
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
    row.getByRole("button", {
      name: new RegExp(`${STRINGS.statuses.in_progress}$`, "u"),
    }),
  ).toBeTruthy();
});

/** Without it, the panel lies over the page. The answer takes the room away or gives it back. */
const makeRoomForPanel = (hasRoom = true) => {
  const list = Object.assign(new EventTarget(), { matches: hasRoom });
  vi.stubGlobal("matchMedia", () => list);

  return (matches: boolean) => {
    list.matches = matches;
    act(() => {
      list.dispatchEvent(new Event("change"));
    });
  };
};

const findCell = (label: string, stepName: string) =>
  screen.findByRole("button", {
    name: new RegExp(`^${label}, ${stepName}: `, "u"),
  });

const ON_CRYSTALS: Schema<"SeriesMatrix"> = {
  ...MATRIX,
  series: { ...SERIES, steps: [ANNEALING] },
  steps: [
    { id: ANNEALING.id, completion: { done: 1, total: 1, percent: 100 } },
  ],
  samples: [sample(1, ["done"])],
};

test("the panel shows every piece and which of them gave the status", async () => {
  makeRoomForPanel();
  server.matrix = ON_CRYSTALS;
  server.cell = {
    ...CELL,
    pieces: [
      piece(1, {
        status: "redo",
        attempts: [
          attempt(1, {
            state: "redo",
            redo_reason: "Invented: a contact came off",
            confirmed_by: null,
            confirmed_at: null,
          }),
        ],
      }),
      piece(2, {
        status: "done",
        decides_status: true,
        attempts: [attempt(2)],
      }),
      piece(3, {
        status: null,
        attempts: [attempt(3, { is_in_history: true })],
      }),
    ],
  };
  await open();
  fireEvent.click(await findCell("INVENTED-01", ANNEALING.name));

  const panel = within(screen.getByRole("complementary"));
  const items = await Promise.all(
    [1, 2, 3].map(async (number) => {
      const heading = await panel.findByRole("heading", {
        name: `INVENTED-01-C${String(number)}`,
      });

      return heading.closest("li")?.textContent ?? "";
    }),
  );
  expect(
    items.map((text) => text.includes(STRINGS.cell.decidesStatus)),
  ).toEqual([false, true, false]);
  expect(items[0]).toContain(STRINGS.statuses.redo);
  expect(items[0]).toContain("Invented: a contact came off");
  expect(items[0]).not.toContain(STRINGS.cell.confirmedBy);
  expect(items[1]).toContain(
    `${STRINGS.cell.performedBy}Invented Colleague${STRINGS.cell.startedOn(new Date("2026-09-10T08:00:00Z"))}`,
  );
  expect(items[1]).toContain(
    `${STRINGS.cell.confirmedBy}${ME.name}${STRINGS.cell.date(new Date("2026-09-12T14:00:00Z"))}`,
  );
  expect(items[2]).toContain(STRINGS.cell.replaced);
  expect(items[2]).toContain(STRINGS.cell.history(1));
});

test("beside the matrix another cell can be chosen, and closing keeps the last one", async () => {
  makeRoomForPanel();
  await open();
  const first = await findCell("INVENTED-01", WEIGHING.name);
  const second = await findCell("INVENTED-02", XRD.name);
  fireEvent.click(first);
  fireEvent.click(second);

  const panel = screen.getByRole("complementary");
  expect(panel.getAttribute("aria-labelledby")).toBeTruthy();
  expect(within(panel).getByRole("heading", { level: 2 }).textContent).toBe(
    `INVENTED-02${XRD.name}`,
  );
  expect(document.activeElement).toBe(panel);
  expect(first.getAttribute("aria-current")).toBeNull();

  fireEvent.keyDown(panel, { key: "Escape" });

  expect(screen.queryByRole("complementary")).toBeNull();
  expect(second.getAttribute("aria-current")).toBe("true");
  expect(document.activeElement).toBe(second);
});

test("on a narrow screen the panel lies over the page and gives the focus back", async () => {
  await open();
  const cell = await findCell("INVENTED-03", WEIGHING.name);
  fireEvent.click(cell);

  const panel = await screen.findByRole("dialog");
  expect(panel.textContent).toContain("Invented: the crystals cracked");
  fireEvent.click(
    within(panel).getByRole("button", { name: STRINGS.cell.close }),
  );

  await waitFor(() => {
    expect(screen.queryByRole("dialog")).toBeNull();
    expect(document.activeElement).toBe(cell);
  });
  expect(cell.getAttribute("aria-current")).toBe("true");
});

test("the panel names the batch, or the steps that the cell waits for", async () => {
  makeRoomForPanel();
  server.cell = {
    ...CELL,
    status: "to_do",
    waits_for: [WEIGHING.id],
    synthesis: { label: "INVENTED-SYN-01", sample_count: 5 },
  };
  await open();
  fireEvent.click(await findCell("INVENTED-02", XRD.name));

  const panel = within(screen.getByRole("complementary"));
  expect(
    await panel.findByText(STRINGS.cell.waitsFor([WEIGHING.name])),
  ).toBeTruthy();
  expect(panel.getByText("INVENTED-SYN-01").parentElement?.textContent).toBe(
    `${STRINGS.cell.synthesis(5)} INVENTED-SYN-01`,
  );
  expect(panel.getByText(STRINGS.cell.noAttempts)).toBeTruthy();
});

test("choosing the same cell again leads back into the open panel", async () => {
  makeRoomForPanel();
  await open();
  const cell = await findCell("INVENTED-01", WEIGHING.name);
  fireEvent.click(cell);
  cell.focus();
  fireEvent.click(cell);

  expect(document.activeElement).toBe(screen.getByRole("complementary"));
});

test("the focus returns to the chosen cell also after the matrix was loaded again", async () => {
  makeRoomForPanel();
  const client = await open();
  fireEvent.click(await findCell("INVENTED-01", WEIGHING.name));
  server.matrix = {
    ...MATRIX,
    steps: MATRIX.steps.map(({ id }) => ({
      id,
      completion: { done: 99, total: 100, percent: 99 },
    })),
  };
  await act(() => client.invalidateQueries());
  await screen.findAllByText(STRINGS.percent(99), { exact: false });
  fireEvent.keyDown(screen.getByRole("complementary"), { key: "Escape" });

  expect(document.activeElement).toBe(
    await findCell("INVENTED-01", WEIGHING.name),
  );
});

test("a panel that moves beside the matrix keeps the focus", async () => {
  const changeRoom = makeRoomForPanel(false);
  await open();
  fireEvent.click(await findCell("INVENTED-01", WEIGHING.name));
  await screen.findByRole("dialog");
  changeRoom(true);
  // The panel over the page gives the focus back in a timer of its own.
  await act(() => new Promise((resolve) => setTimeout(resolve, 0)));

  expect(document.activeElement).toBe(screen.getByRole("complementary"));
});

const tabStops = () =>
  within(screen.getByRole("grid", { name: STRINGS.matrix }))
    .getAllByRole("button")
    .filter(({ tabIndex }) => tabIndex === 0);

test("the arrow keys walk the cells, and Tab comes back to the last one", async () => {
  await open();
  const first = await findCell("INVENTED-01", WEIGHING.name);
  expect(tabStops()).toEqual([first]);

  first.focus();
  fireEvent.keyDown(first, { key: "ArrowDown" });
  const below = await findCell("INVENTED-02", WEIGHING.name);
  expect(document.activeElement).toBe(below);
  fireEvent.keyDown(below, { key: "ArrowRight" });

  const last = await findCell("INVENTED-02", XRD.name);
  expect(document.activeElement).toBe(last);
  expect(tabStops()).toEqual([last]);
});

test("the table scrolls to the cell of a key, and not when the panel closes", async () => {
  makeRoomForPanel();
  await open();
  const cell = await findCell("INVENTED-01", WEIGHING.name);
  const scroll = vi.mocked(Element.prototype.scrollIntoView);
  cell.focus();
  fireEvent.keyUp(cell, { key: "Tab" });
  expect(scroll.mock.contexts).toEqual([cell.closest("td")]);

  // Already there, but the table can be scrolled away from it.
  fireEvent.keyDown(cell, { key: "Home" });
  expect(scroll).toHaveBeenCalledTimes(2);

  fireEvent.click(cell);
  fireEvent.keyDown(screen.getByRole("complementary"), { key: "Escape" });
  expect(document.activeElement).toBe(cell);
  expect(scroll).toHaveBeenCalledTimes(2);
});

test("PageDown goes one row less than fits below the header", async () => {
  await open();
  const cell = await findCell("INVENTED-01", WEIGHING.name);
  vi.spyOn(Element.prototype, "clientHeight", "get").mockReturnValue(100);
  vi.spyOn(HTMLElement.prototype, "offsetTop", "get").mockReturnValue(40);
  vi.spyOn(HTMLElement.prototype, "offsetHeight", "get").mockReturnValue(20);
  cell.focus();
  fireEvent.keyDown(cell, { key: "PageDown" });

  // Three rows fit.
  expect(document.activeElement).toBe(
    await findCell("INVENTED-03", WEIGHING.name),
  );
});

test("a key with Shift, Alt or Meta is left to the browser", async () => {
  await open();
  const cell = await findCell("INVENTED-01", WEIGHING.name);
  cell.focus();

  for (const modifier of ["shiftKey", "altKey", "metaKey"]) {
    fireEvent.keyDown(cell, { key: "ArrowDown", [modifier]: true });
  }
  expect(document.activeElement).toBe(cell);
});

test("at the edge an arrow key is left to the browser, for scrolling", async () => {
  await open();
  const first = await findCell("INVENTED-01", WEIGHING.name);
  first.focus();

  // False would mean that the default was prevented.
  expect(fireEvent.keyDown(first, { key: "ArrowLeft" })).toBe(true);
  expect(document.activeElement).toBe(first);
  expect(fireEvent.keyDown(first, { key: "ArrowRight" })).toBe(false);
});

test("the cell keeps the focus when the matrix is loaded again", async () => {
  const client = await open();
  const cell = await findCell("INVENTED-02", XRD.name);
  cell.focus();
  server.matrix = {
    ...MATRIX,
    steps: MATRIX.steps.map(({ id }) => ({
      id,
      completion: { done: 99, total: 100, percent: 99 },
    })),
  };
  await act(() => client.invalidateQueries());
  await screen.findAllByText(STRINGS.percent(99), { exact: false });

  expect(document.activeElement).toBe(cell);
});

test("Tab reaches the first cell once the last one is gone", async () => {
  const client = await open();
  (await findCell("INVENTED-03", XRD.name)).focus();
  server.matrix = { ...MATRIX, samples: MATRIX.samples.slice(0, 2) };
  await act(() => client.invalidateQueries());
  await waitFor(() => {
    expect(screen.queryByText("INVENTED-03")).toBeNull();
  });

  expect(tabStops()).toEqual([await findCell("INVENTED-01", WEIGHING.name)]);
});

test("a new column appears in every row, also if the samples are the same", async () => {
  const client = await open();
  await findRow("INVENTED-01");
  const added = {
    id: "00000000-0000-0000-0000-0000000000d3",
    name: "y",
    quantity: "number",
    unit: "1",
    value_count: 0,
  };
  server.matrix = {
    ...MATRIX,
    series: { ...SERIES, parameters: [...SERIES.parameters, added] },
  };
  await act(() => client.invalidateQueries());
  await screen.findByRole("columnheader", { name: "y" });

  expect(cellTexts(await findRow("INVENTED-01"))).toHaveLength(5);
});

test("a skipped cell still names the state of its attempt", async () => {
  makeRoomForPanel();
  server.cell = {
    ...CELL,
    status: "skipped",
    attempts: [
      attempt(1, {
        state: "in_progress",
        confirmed_by: null,
        confirmed_at: null,
      }),
    ],
  };
  await open();
  fireEvent.click(await findCell("INVENTED-01", XRD.name));

  const panel = within(screen.getByRole("complementary"));
  expect(await panel.findByText(STRINGS.statuses.in_progress)).toBeTruthy();
});

test("a series without samples says so", async () => {
  server.matrix = { ...MATRIX, samples: [] };
  await open();

  expect(await screen.findByText(STRINGS.noSamples.title)).toBeTruthy();
  expect(screen.queryByRole("grid")).toBeNull();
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
  // Nothing in it can have the focus, so the frame has it, for scrolling.
  expect(screen.getByRole("region", { name: STRINGS.matrix }).tabIndex).toBe(0);
});

test("a series that the person cannot open looks like a missing one", async () => {
  server.matrix = undefined;
  await open();

  expect(
    await screen.findByText(SHARED_STRINGS.states.noAccess.title),
  ).toBeTruthy();
});
