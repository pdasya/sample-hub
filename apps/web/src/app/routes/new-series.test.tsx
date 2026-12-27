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

import { SAMPLE_GRID_STRINGS } from "@features/sample-grid/config/strings";
import { NEW_SERIES_STRINGS } from "@pages/new-series/config/strings";
import { SERIES_LIST_STRINGS } from "@pages/series-list/config/strings";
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

const {
  basics,
  formula,
  parameters,
<<<<<<< HEAD
  steps,
  submit,
  submitWithSamples,
  cancel,
  viewer,
} = NEW_SERIES_STRINGS;
const { samples, values } = SAMPLE_GRID_STRINGS;
=======
  samples,
  steps,
  submit,
  submitWithSamples,
  values,
  cancel,
  viewer,
} = NEW_SERIES_STRINGS;
>>>>>>> origin/main
const { leave } = APP_STRINGS.unsaved;

const ME: Schema<"CurrentAccount"> = {
  id: "00000000-0000-0000-0000-000000000001",
  name: "Invented Person",
  email: "person@example.com",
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
const PATHS = workspacePaths(GROUP.id);

const stepType = (
  name: string,
  result: Schema<"StepResult">,
): Schema<"StepTypeSummary"> => ({
  id: `type ${name}`,
  code: name.toLowerCase(),
  name,
  kind: "measurement",
  result,
  quantity: null,
  unit: null,
  done_on: "crystal",
});
const TYPES = [
  stepType("Synthesis", "check"),
  stepType("Annealing", "check"),
  stepType("Hall", "file"),
  stepType("XRD", "file"),
];

const step = (
  name: string,
  required: string[],
  isExtra = false,
): Schema<"TemplateStepSummary"> => ({
  id: `step ${name}`,
  step_type_id: `type ${name}`,
  name,
  done_on: "crystal",
  is_optional: false,
  is_extra: isExtra,
  required_step_ids: required.map((other) => `step ${other}`),
});
const CRYSTALS: Schema<"StepTemplateSummary"> = {
  id: "00000000-0000-0000-0000-0000000000d1",
  name: "Invented crystals",
  is_default: true,
  steps: [
    step("Synthesis", []),
    step("Annealing", ["Synthesis"]),
    step("Hall", ["Annealing"], true),
  ],
  version: 1,
  can_edit: true,
};
const PLATES: Schema<"StepTemplateSummary"> = {
  ...CRYSTALS,
  id: "00000000-0000-0000-0000-0000000000d2",
  name: "Invented plates",
  is_default: false,
  steps: [step("XRD", [])],
};

const sentStep = (
  name: string,
  required: number[],
  part: Partial<Schema<"NewStep">> = {},
): Schema<"NewStep"> => ({
  step_type_id: `type ${name}`,
  name,
  done_on: "crystal",
  is_optional: false,
  required_steps: required,
  ...part,
});
const QUANTITIES: Schema<"QuantitySummary">[] = [
  { code: "number", name: "Number", units: ["1", "%"], default_unit: "1" },
  {
    code: "temperature",
    name: "Temperature",
    units: ["K", "°C"],
    default_unit: "K",
  },
];

/** Stands in for the API. `refusal` is its answer to a new series. */
const server = {
  workspace: GROUP,
  templates: [CRYSTALS, PLATES],
  series: [] as Schema<"SeriesSummary">[],
  refusal: undefined as (() => Response) | undefined,
  received: [] as Schema<"NewSeries">[],
  /** IDs of samples that exist. */
  labels: [] as string[],
};

const createSeries = (body: Schema<"NewSeries">) => {
  server.received.push(body);

  if (server.refusal !== undefined) {
    return server.refusal();
  }
  const created: Schema<"SeriesSummary"> = {
    id: "00000000-0000-0000-0000-0000000000e1",
    name: body.name,
    formula: body.formula,
    owner: { account_id: ME.id, name: ME.name },
    parameters: [],
    steps: [],
    group_access: "view",
    version: 1,
    can_edit: true,
    can_manage: true,
  };
  server.series = [created];

  return Response.json(created, { status: 201 });
};

const matrixOf = (series: Schema<"SeriesSummary">): Schema<"SeriesMatrix"> => ({
  series,
  completion: { done: 0, total: 0, percent: null },
  steps: [],
  samples: [],
});

const takenLabels = (query: URLSearchParams) => {
  const [before = "", after = ""] = (query.get("label_pattern") ?? "").split(
    "###",
  );

  return Array.from({ length: Number(query.get("count")) }, (_, index) =>
    String(Number(query.get("first_number")) + index).padStart(3, "0"),
  )
    .map((number) => `${before}${number}${after}`)
    .filter((label) => server.labels.includes(label));
};

const answer = async (request: Request) => {
  if (request.method === "POST") {
    return createSeries((await request.json()) as Schema<"NewSeries">);
  }
  const { pathname, searchParams } = new URL(request.url);
  const [created] = server.series;
  const answers: Record<string, unknown> = {
    "/api/session": ME,
    "/api/workspaces": [server.workspace],
    "/api/quantities": QUANTITIES,
    [`/api/workspaces/${GROUP.id}/step-templates`]: server.templates,
    [`/api/workspaces/${GROUP.id}/step-types`]: TYPES,
    [`/api/workspaces/${GROUP.id}/series`]: server.series,
    [`/api/workspaces/${GROUP.id}/taken-sample-labels`]:
      takenLabels(searchParams),
    ...(created && {
      [`/api/workspaces/${GROUP.id}/series/${created.id}/matrix`]:
        matrixOf(created),
    }),
  };

  return Response.json(answers[pathname]);
};

const refuseWith = (...details: Partial<Schema<"ErrorDetail">>[]) => {
  server.refusal = () =>
    Response.json(
      {
        code: ApiErrorCode.ValidationError,
        message: "for developers",
        details: details.map((detail) => ({
          code: "invented",
          message: "for developers",
          position: null,
          label: null,
          ...detail,
        })),
      },
      { status: 422 },
    );
};

beforeEach(() => {
  Object.assign(server, {
    workspace: GROUP,
    templates: [CRYSTALS, PLATES],
    series: [],
    refusal: undefined,
    received: [],
    labels: [],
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

const open = async () => {
  await router.navigate(PATHS.series);
  await router.navigate(PATHS.newSeries);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
  await screen.findByRole("heading", { name: NEW_SERIES_STRINGS.title });
};

const openForm = async () => {
  await open();

  return screen.findByLabelText<HTMLInputElement>(basics.name);
};

const type = (field: HTMLElement, value: string) => {
  fireEvent.change(field, { target: { value } });
};

const send = () => {
  fireEvent.click(screen.getByRole("button", { name: submit }));
};

const choose = async (field: HTMLElement, option: string) => {
  fireEvent.keyDown(field, { key: "Enter" });
  const item = await screen.findByRole("option", { name: option });
  fireEvent.keyDown(item, { key: "Enter" });
  await waitFor(() => {
    expect(screen.queryByRole("option")).toBeNull();
  });
};

const addParameter = (number: number) => {
  fireEvent.click(screen.getByRole("button", { name: parameters.add }));

  return within(
    screen.getByRole("group", { name: parameters.numbered(number) }),
  );
};

const choiceIn = (row: ReturnType<typeof within>, label: string) =>
  row.getByRole("combobox", { name: new RegExp(`^${label}`) });

const sourceField = () =>
  screen.getByRole("combobox", { name: new RegExp(`^${steps.source}`) });

const stepRow = (number: number) =>
  within(
    screen.getByRole("group", {
      name: new RegExp(`^${steps.numbered(number)}\\b`),
    }),
  );

const nameFields = () =>
  screen
    .getAllByRole("group", { name: /^Step \d+/ })
    .map((row) => within(row).getByLabelText<HTMLInputElement>(steps.name));

const stepNames = () => nameFields().map(({ value }) => value);

const press = (name: string) => {
  fireEvent.click(screen.getByRole("button", { name }));
};

/** With the menu. Dragging needs a layout, which jsdom does not have. */
const move = async (name: string, item: string) => {
  const handle = screen.getByRole("button", {
    name: new RegExp(`^Move ${name}, `),
  });
  fireEvent.click(handle);
  fireEvent.click(await screen.findByRole("menuitem", { name: item }));
  await waitFor(() => {
    expect(document.activeElement).toBe(handle);
  });
};

const errorOf = (field: HTMLElement) =>
  document.getElementById(field.getAttribute("aria-describedby") ?? "")
    ?.textContent;

const findQuestion = () =>
  screen.findByRole("alertdialog", { name: leave.title });

test("a series with parameters is created and opens", async () => {
  const name = await openForm();
  type(name, "  Invented alloys ");
  type(screen.getByLabelText(basics.formula), "Bi2-xSbxTe3");
  const first = addParameter(1);
  type(first.getByLabelText(parameters.name), "x");
  await choose(choiceIn(first, parameters.quantity), "Number");
  const second = addParameter(2);
  type(second.getByLabelText(parameters.name), "T_ann");
  await choose(choiceIn(second, parameters.quantity), "Temperature");
  await choose(choiceIn(second, parameters.unit), "°C");

  send();

  expect(
    await screen.findByRole("heading", { name: "Invented alloys" }),
  ).toBeTruthy();
  expect(router.state.location.pathname).toBe(
    PATHS.oneSeries(server.series[0]?.id ?? ""),
  );
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(server.received).toEqual([
    {
      name: "Invented alloys",
      formula: "Bi2-xSbxTe3",
      parameters: [
        { name: "x", quantity: "number", unit: "1" },
        { name: "T_ann", quantity: "temperature", unit: "°C" },
      ],
      steps: [sentStep("Synthesis", []), sentStep("Annealing", [0])],
    },
  ]);
});

test("only a name is needed, and a series can start without steps", async () => {
  const name = await openForm();
  type(name, "Invented");
  await choose(sourceField(), steps.noSteps);
  expect(screen.getByText(steps.empty)).toBeTruthy();

  send();

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received).toEqual([
    { name: "Invented", formula: null, parameters: [], steps: [] },
  ]);
});

test("missing and repeated values are named next to their fields and not sent", async () => {
  const name = await openForm();
  const first = addParameter(1);
  type(first.getByLabelText(parameters.name), "x");
  await choose(choiceIn(first, parameters.quantity), "Number");
  const second = addParameter(2);
  type(second.getByLabelText(parameters.name), " x");

  send();

  expect(errorOf(name)).toBe(basics.nameMissing);
  expect(document.activeElement).toBe(name);
  const repeated = second.getByLabelText<HTMLInputElement>(parameters.name);
  expect(errorOf(repeated)).toBe(parameters.nameRepeated);
  expect(errorOf(choiceIn(second, parameters.quantity))).toBe(
    parameters.quantityMissing,
  );
  expect(repeated.value).toBe(" x");
  expect(server.received).toEqual([]);

  // The other one of the two gets a new name.
  type(first.getByLabelText(parameters.name), "y");
  expect(errorOf(repeated)).toBeUndefined();
});

/** A parameter with a list of values. */
const addValues = async (number: number, name: string, typed: string) => {
  const row = addParameter(number);
  type(row.getByLabelText(parameters.name), name);
  await choose(choiceIn(row, parameters.quantity), "Number");
  fireEvent.click(row.getByRole("radio", { name: values.modes.list }));
  type(row.getByLabelText(values.list), typed);

  return row;
};

const idsField = () => screen.getByLabelText(samples.labelPattern);

const cells = () =>
  within(screen.getByRole("grid"))
    .getAllByRole("button")
    .map(({ textContent }) => textContent);

test("samples are counted while values are typed, left out and created", async () => {
  type(await openForm(), "Invented");
<<<<<<< HEAD
  expect(screen.getByText(NEW_SERIES_STRINGS.noSamples)).toBeTruthy();
=======
  expect(screen.getByText(samples.empty)).toBeTruthy();
>>>>>>> origin/main
  const x = addParameter(1);
  type(x.getByLabelText(parameters.name), "x");
  await choose(choiceIn(x, parameters.quantity), "Number");
  type(x.getByLabelText(values.from), "0");
  type(x.getByLabelText(values.to), "0.02");
  expect(
    screen.getByText(samples.unfinished("x", values.stepMissing)),
  ).toBeTruthy();
  type(x.getByLabelText(values.step), "0.01");
  await addValues(2, "y", "5 7");
  expect(screen.getByText(samples.count(6))).toBeTruthy();

  type(idsField(), "INV-###");
  type(screen.getByLabelText(samples.firstNumber), "11");
  expect(
    screen.getByText(
      `${samples.count(6)}, ${samples.labels("INV-011", "INV-016")}`,
    ),
  ).toBeTruthy();
  // Each row has the values of x, and the last parameter changes first.
  expect(cells()).toEqual(["011", "013", "015", "012", "014", "016"]);

  press(samples.cell("x = 0.01, y = 5", "INV-013"));
  expect(cells()).toEqual(["011", "", "014", "012", "013", "015"]);
  press(submitWithSamples(5));

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received[0]?.samples).toEqual({
    label_pattern: "INV-###",
    first_number: 11,
    parameters: [
      { parameter: 0, values: ["0.00", "0.01", "0.02"] },
      { parameter: 1, values: ["5", "7"] },
    ],
    left_out: [[1, 0]],
  });
});

test("every further parameter has tables of its own", async () => {
  await openForm();
  await addValues(1, "x", "1 2");
  await addValues(2, "y", "1 2");
  await addValues(3, "z", "8 9");

  const second = within(
    screen.getByRole("grid", { name: samples.value("z", "9") }),
  );

  expect(
    second.getAllByRole("button").map(({ textContent }) => textContent),
  ).toEqual(["2", "6", "4", "8"]);

  // One tab stop for all of them, and the arrow keys lead from table to table.
  const all = screen
    .getAllByRole("grid")
    .flatMap((grid) => within(grid).getAllByRole("button"));
  expect(all.filter(({ tabIndex }) => tabIndex === 0)).toEqual(all.slice(0, 1));
  const [, , last = document.body] = all;
  act(() => {
    last.focus();
  });
  fireEvent.keyDown(last, { key: "ArrowDown" });
  const below = document.activeElement ?? document.body;
  expect(below.textContent).toBe("2");
  expect(below).toHaveProperty("tabIndex", 0);
  fireEvent.keyDown(below, { key: "ArrowRight" });
  expect(document.activeElement?.textContent).toBe("6");
});

test("taken IDs are shown before saving and stop it", async () => {
  server.labels = ["INV-002"];
  type(await openForm(), "Invented");
  await addValues(1, "x", "1 2 3");
  const ids = idsField();
  type(ids, "INV-###");

  await waitFor(() => {
    expect(errorOf(ids)).toBe(samples.taken(["INV-002"], 0));
  });
  expect(
    screen.getByRole("button", { name: samples.cellTaken("x = 2", "INV-002") }),
  ).toBeTruthy();
  press(submitWithSamples(3));
  expect(document.activeElement).toBe(ids);
  expect(server.received).toEqual([]);

  type(screen.getByLabelText(samples.firstNumber), "3");
  expect(errorOf(ids)).toBeUndefined();
  press(submitWithSamples(3));
  await screen.findByRole("heading", { name: "Invented" });
});

test("IDs that someone takes meanwhile are named after saving was refused", async () => {
  type(await openForm(), "Invented");
  await addValues(1, "x", "1 2");
  const ids = idsField();
  type(ids, "INV-###");
  server.refusal = () => {
    server.labels = ["INV-001"];

    return Response.json(
      {
        code: ApiErrorCode.LabelsTaken,
        message: "for developers",
        details: [
          {
            location: ["body", "samples", "label_pattern"],
            code: "label_taken",
            message: "for developers",
            position: null,
            label: "INV-001",
          },
        ],
      },
      { status: 409 },
    );
  };

  press(submitWithSamples(2));

  await waitFor(() => {
    expect(errorOf(ids)).toBe(samples.taken(["INV-001"], 0));
  });
  expect(document.activeElement).toBe(ids);
  expect(screen.queryByRole("alert")).toBeNull();
});

test("samples need IDs with a place for the number, and finished values", async () => {
  type(await openForm(), "Invented");
  const x = await addValues(1, "x", "1 2");
  const ids = idsField();
  press(submitWithSamples(2));
  expect(errorOf(ids)).toBe(samples.labelMissing);

  type(ids, "INV");
  type(screen.getByLabelText(samples.firstNumber), "-1");
  press(submitWithSamples(2));
  expect(errorOf(ids)).toBe(samples.labelNumber);
  expect(errorOf(screen.getByLabelText(samples.firstNumber))).toBe(
    samples.firstNumberInvalid,
  );

  const list = x.getByLabelText(values.list);
  type(list, "0,5");
  send();
  expect(errorOf(list)).toBe(values.listComma);
  expect(server.received).toEqual([]);
});

test("a value that the API refuses is marked at its parameter", async () => {
  type(await openForm(), "Invented");
  addParameter(1);
  const first = within(
    screen.getByRole("group", { name: parameters.numbered(1) }),
  );
  type(first.getByLabelText(parameters.name), "without values");
  await choose(choiceIn(first, parameters.quantity), "Number");
  const x = await addValues(2, "x", "1 2");
  expect(screen.getByText(samples.unknown(["without values"]))).toBeTruthy();
  type(idsField(), "INV-###");
  refuseWith({
    location: ["body", "samples", "parameters", 0, "values", 1],
    code: "value_out_of_range",
  });

  press(submitWithSamples(2));

  await waitFor(() => {
    expect(errorOf(x.getByLabelText(values.list))).toBe(values.outOfRange);
  });
});

test("a removed parameter is not sent", async () => {
  type(await openForm(), "Invented");
  addParameter(1);
  type(addParameter(2).getByLabelText(parameters.name), "y");
  fireEvent.click(
    screen.getByRole("button", {
      name: parameters.removeNumbered(1),
    }),
  );
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: parameters.add }),
  );
  const left = within(
    screen.getByRole("group", { name: parameters.numbered(1) }),
  );
  await choose(choiceIn(left, parameters.quantity), "Number");

  send();

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received[0]?.parameters).toEqual([
    { name: "y", quantity: "number", unit: "1" },
  ]);
});

test("a wrong formula is shown from the wrong place on, and nothing is lost", async () => {
  const name = await openForm();
  type(name, "Invented");
  const field = screen.getByLabelText<HTMLInputElement>(basics.formula);
  type(field, " Bi2Qq3");
  refuseWith({
    location: ["body", "formula"],
    code: "formula_unknown_element",
    position: 3,
  });

  send();

  await waitFor(() => {
    expect(errorOf(field)).toBe(formula.unknownElement("Qq3"));
  });
  expect(document.activeElement).toBe(field);
  expect([name.value, field.value]).toEqual(["Invented", " Bi2Qq3"]);
  expect(screen.queryByRole("alert")).toBeNull();

  type(field, "Bi2Te3");
  expect(errorOf(field)).toBeUndefined();
});

test("steps are added, moved, renamed and made optional", async () => {
  type(await openForm(), "Invented");
  press("XRD");
  press("Hall");
  expect(stepNames()).toEqual(["Synthesis", "Annealing", "XRD", "Hall"]);
  // The template says what its extra step waits for.
  expect(stepRow(4).getByText("Annealing")).toBeTruthy();

  await move("Hall", steps.moveUp);
  expect(stepNames()).toEqual(["Synthesis", "Annealing", "Hall", "XRD"]);
  await move("Hall", steps.moveToStart);
  expect(stepNames()).toEqual(["Hall", "Synthesis", "Annealing", "XRD"]);
  expect(screen.getByText(steps.moved("Hall", 1, 4))).toBeTruthy();
  expect(
    screen.getByRole("button", { name: steps.move("Hall", 1, 4) }),
  ).toBeTruthy();
  fireEvent.click(stepRow(1).getByRole("switch", { name: steps.optional }));
  type(stepRow(3).getByLabelText(steps.name), "First annealing");
  await choose(choiceIn(stepRow(4), steps.doneOn), steps.places.synthesis);

  send();

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received[0]?.steps).toEqual([
    sentStep("Hall", [2], { is_optional: true }),
    sentStep("Synthesis", []),
    sentStep("Annealing", [1], { name: "First annealing" }),
    sentStep("XRD", [], { done_on: "synthesis" }),
  ]);
});

test("pressing the handle of a step again closes its menu", async () => {
  await openForm();
  const handle = screen.getByRole("button", {
    name: steps.move("Annealing", 2, 2),
  });
  const pressHandle = () => {
    fireEvent.pointerDown(handle, { button: 0 });
    fireEvent.click(handle);
  };

  pressHandle();
  await screen.findByRole("menu");
  // Only then does the menu listen for a press outside of it.
  await act(() => new Promise((resolve) => setTimeout(resolve)));
  pressHandle();

  await waitFor(() => {
    expect(screen.queryByRole("menu")).toBeNull();
  });
  expect(document.activeElement).toBe(handle);
});

test("behind a removed step counts what that one needs", async () => {
  type(await openForm(), "Invented");
  press("Hall");
  press(steps.remove("Annealing"));
  expect(stepNames()).toEqual(["Synthesis", "Hall"]);
  expect(stepRow(2).getByText("Synthesis")).toBeTruthy();
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: steps.remove("Hall") }),
  );

  send();

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received[0]?.steps).toEqual([
    sentStep("Synthesis", []),
    sentStep("Hall", [0]),
  ]);
});

test("removing keeps the focus next to the removed step", async () => {
  await openForm();
  const focused = () => document.activeElement?.getAttribute("aria-label");

  press(steps.remove("Annealing"));
  expect(focused()).toBe(steps.remove("Synthesis"));

  press(steps.remove("Synthesis"));
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: "Synthesis" }),
  );
});

test("Enter in the list of templates does not answer the question", async () => {
  await openForm();
  press(steps.remove("Annealing"));
  fireEvent.keyDown(sourceField(), { key: "Enter" });

  // False if the browser's own reaction to the key, a click, is prevented.
  const isClicked = fireEvent.keyDown(
    await screen.findByRole("option", { name: PLATES.name }),
    { key: "Enter" },
  );

  expect(isClicked).toBe(false);
  await screen.findByRole("alertdialog", { name: steps.replace.title });
});

test("changed steps are replaced only after a question", async () => {
  await openForm();
  press(steps.remove("Annealing"));

  await choose(sourceField(), PLATES.name);
  fireEvent.click(
    await screen.findByRole("button", { name: steps.replace.cancel }),
  );
  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  expect(stepNames()).toEqual(["Synthesis"]);
  expect(sourceField().textContent).toBe(CRYSTALS.name);

  await choose(sourceField(), PLATES.name);
  fireEvent.click(
    await screen.findByRole("button", { name: steps.replace.confirm }),
  );
  await waitFor(() => {
    expect(document.activeElement).toBe(sourceField());
  });
  expect(stepNames()).toEqual(["XRD"]);

  // Nothing of the new ones was changed.
  await choose(sourceField(), CRYSTALS.name);
  expect(stepNames()).toEqual(["Synthesis", "Annealing"]);
});

test("wrong names of steps are marked before and after sending", async () => {
  type(await openForm(), "Invented");
  type(stepRow(2).getByLabelText(steps.name), "synthesis ");
  send();
  expect(nameFields().map(errorOf)).toEqual([undefined, steps.nameRepeated]);

  type(stepRow(1).getByLabelText(steps.name), " ");
  expect(nameFields().map(errorOf)).toEqual([undefined, undefined]);
  send();
  expect(nameFields().map(errorOf)).toEqual([steps.nameMissing, undefined]);

  type(stepRow(1).getByLabelText(steps.name), "Growth");
  refuseWith({ location: ["body", "steps", 1, "name"], code: "repeated_step" });
  send();
  await waitFor(() => {
    expect(nameFields().map(errorOf)).toEqual([undefined, steps.nameRepeated]);
  });
  expect(document.activeElement).toBe(nameFields()[1]);
});

test("without a default template one has to be chosen, or a step added", async () => {
  server.templates = [PLATES];
  type(await openForm(), "Invented");
  send();
  expect(errorOf(sourceField())).toBe(steps.sourceMissing);
  expect(server.received).toEqual([]);

  press("Hall");
  expect(errorOf(sourceField())).toBeUndefined();
  send();
  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received[0]?.steps).toEqual([sentStep("Hall", [])]);
});

test("changed steps are unsaved input too", async () => {
  await openForm();
  const isAsked = () =>
    !globalThis.dispatchEvent(new Event("beforeunload", { cancelable: true }));

  await move("Synthesis", steps.moveDown);
  expect(isAsked()).toBe(true);

  await move("Synthesis", steps.moveUp);
  expect(isAsked()).toBe(false);
});

test("a problem without a field is shown above the buttons", async () => {
  type(await openForm(), "Invented");
  refuseWith({ location: ["body", "invented"] });

  send();

  const alert = await screen.findByRole("alert");
  expect(alert.textContent).toContain(
    SHARED_STRINGS.failedChange.invalid.title,
  );
});

test("the fields are locked while the series is being created", async () => {
  const name = await openForm();
  type(name, "Invented");
  let respond: (response: Response) => void = () => undefined;
  vi.stubGlobal("fetch", (request: Request) =>
    request.method === "POST"
      ? new Promise<Response>((resolve) => {
          respond = resolve;
        })
      : answer(request),
  );

  send();

  await screen.findByRole("button", { name: NEW_SERIES_STRINGS.submitting });
  expect(name.matches(":disabled")).toBe(true);

  respond(
    Response.json(
      { code: ApiErrorCode.InternalError, message: "", details: [] },
      { status: 500 },
    ),
  );
  await screen.findByRole("alert");
  expect(name.matches(":disabled")).toBe(false);
  expect(name.value).toBe("Invented");
});

test("a viewer gets no form", async () => {
  server.workspace = { ...GROUP, role: "viewer", can_edit: false };
  await open();

  expect(await screen.findByText(viewer.title)).toBeTruthy();
  expect(screen.queryByRole("button", { name: submit })).toBeNull();

  fireEvent.click(screen.getByRole("link", { name: viewer.back }));
  await screen.findByRole("heading", { name: SERIES_LIST_STRINGS.title });
  expect(
    screen.queryByRole("link", { name: SERIES_LIST_STRINGS.newSeries }),
  ).toBeNull();
});

test.each([
  [
    "a link",
    () => {
      fireEvent.click(screen.getByRole("link", { name: cancel }));
    },
  ],
  ["Back", () => router.navigate(-1)],
])("%s asks before an unfinished form is lost", async (_, leavePage) => {
  const name = await openForm();
  type(name, "Invented");

  await act(async () => {
    await leavePage();
  });
  fireEvent.click(
    within(await findQuestion()).getByRole("button", {
      name: APP_STRINGS.unsaved.stay,
    }),
  );

  await waitFor(() => {
    expect(screen.queryByRole("alertdialog")).toBeNull();
  });
  expect(router.state.location.pathname).toBe(PATHS.newSeries);
  expect(name.value).toBe("Invented");

  await act(async () => {
    await leavePage();
  });
  fireEvent.click(
    within(await findQuestion()).getByRole("button", { name: leave.confirm }),
  );

  await screen.findByRole("heading", { name: SERIES_LIST_STRINGS.title });
  await waitFor(() => {
    expect(document.activeElement).toBe(screen.getByRole("main"));
  });
});

test("the browser asks before the tab is closed only while something is typed", async () => {
  const name = await openForm();
  const isAsked = () =>
    !globalThis.dispatchEvent(new Event("beforeunload", { cancelable: true }));
  expect(isAsked()).toBe(false);

  type(name, "Invented");
  expect(isAsked()).toBe(true);

  type(name, "");
  expect(isAsked()).toBe(false);
});

test("an empty form is left without a question", async () => {
  await openForm();

  fireEvent.click(screen.getByRole("link", { name: cancel }));

  await screen.findByRole("heading", { name: SERIES_LIST_STRINGS.title });
});
