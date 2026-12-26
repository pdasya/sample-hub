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

const { basics, formula, parameters, submit, cancel, viewer } =
  NEW_SERIES_STRINGS;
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

const step = (name: string, isExtra: boolean) => ({
  id: `step ${name}`,
  step_type_id: `type ${name}`,
  name,
  done_on: "synthesis" as const,
  is_optional: false,
  is_extra: isExtra,
  required_step_ids: [],
});
const CRYSTALS: Schema<"StepTemplateSummary"> = {
  id: "00000000-0000-0000-0000-0000000000d1",
  name: "Invented crystals",
  is_default: true,
  steps: [step("Weighing", false), step("Hall", true)],
  version: 1,
  can_edit: true,
};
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
  templates: [CRYSTALS],
  series: [] as Schema<"SeriesSummary">[],
  refusal: undefined as (() => Response) | undefined,
  received: [] as Schema<"NewSeries">[],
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

const answer = async (request: Request) => {
  if (request.method === "POST") {
    return createSeries((await request.json()) as Schema<"NewSeries">);
  }
  const answers: Record<string, unknown> = {
    "/api/session": ME,
    "/api/workspaces": [server.workspace],
    "/api/quantities": QUANTITIES,
    [`/api/workspaces/${GROUP.id}/step-templates`]: server.templates,
    [`/api/workspaces/${GROUP.id}/series`]: server.series,
  };

  return Response.json(answers[new URL(request.url).pathname]);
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
    templates: [CRYSTALS],
    series: [],
    refusal: undefined,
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

const errorOf = (field: HTMLElement) =>
  document.getElementById(field.getAttribute("aria-describedby") ?? "")
    ?.textContent;

const findQuestion = () =>
  screen.findByRole("alertdialog", { name: leave.title });

test("a series with parameters is created and stands in the list", async () => {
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
  expect(router.state.location.pathname).toBe(PATHS.series);
  expect(screen.queryByRole("alertdialog")).toBeNull();
  expect(server.received).toEqual([
    {
      name: "Invented alloys",
      formula: "Bi2-xSbxTe3",
      parameters: [
        { name: "x", quantity: "number", unit: "1" },
        { name: "T_ann", quantity: "temperature", unit: "°C" },
      ],
      step_template_id: CRYSTALS.id,
    },
  ]);
});

test("only a name is needed, and a series can start without steps", async () => {
  const name = await openForm();
  expect(screen.getByText(basics.stepsOfPlan(["Weighing"]))).toBeTruthy();
  type(name, "Invented");
  await choose(
    screen.getByRole("combobox", { name: new RegExp(`^${basics.steps}`) }),
    basics.noSteps,
  );

  send();

  await screen.findByRole("heading", { name: "Invented" });
  expect(server.received).toEqual([
    { name: "Invented", formula: null, parameters: [], step_template_id: null },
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

test("a plan that was deleted in the meantime has to be replaced", async () => {
  type(await openForm(), "Invented");
  refuseWith({ location: ["body", "step_template_id"] });
  server.templates = [];

  send();

  const plan = await screen.findByRole("combobox", {
    name: new RegExp(`^${basics.steps}`),
  });
  await waitFor(() => {
    expect(errorOf(plan)).toBe(basics.stepsDeleted);
  });
  expect(plan.textContent).toBe(basics.stepsPlaceholder);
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
