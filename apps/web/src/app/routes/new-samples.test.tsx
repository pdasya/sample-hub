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

import { SAMPLE_GRID_STRINGS } from "@features/sample-grid/config/strings";
import { NEW_SAMPLES_STRINGS as STRINGS } from "@pages/new-samples/config/strings";
import { SERIES_STRINGS } from "@pages/series/config/strings";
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

const { samples, values } = SAMPLE_GRID_STRINGS;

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
const X = "00000000-0000-0000-0000-0000000000d1";
const T_ANN = "00000000-0000-0000-0000-0000000000d2";
const SERIES: Schema<"SeriesSummary"> = {
  id: "00000000-0000-0000-0000-0000000000c1",
  name: "Invented crystals",
  formula: null,
  owner: { account_id: ME.id, name: ME.name },
  parameters: [
    { id: X, name: "x", quantity: "number", unit: "1", value_count: 1 },
    {
      id: T_ANN,
      name: "T_ann",
      quantity: "temperature",
      unit: "°C",
      value_count: 1,
    },
  ],
  steps: [],
  group_access: "edit",
  version: 4,
  can_edit: true,
  can_manage: false,
};
const PATHS = workspacePaths(GROUP.id);
const SERIES_PATH = `/api/workspaces/${GROUP.id}/series/${SERIES.id}`;

const sample = (label: string): Schema<"MatrixSampleSummary"> => ({
  id: `sample ${label}`,
  label,
  composition: null,
  drop_reason: null,
  values: [],
  completion: { done: 0, total: 0, percent: null },
  cells: [],
});

/** Stands in for the API. `refusal` is its answer to new samples. */
const server = {
  series: SERIES,
  labels: [] as string[],
  /** Undefined if this person may not ask. */
  taken: [] as string[] | undefined,
  refusal: undefined as (() => Response) | undefined,
  received: [] as Schema<"NewSamples">[],
};

const answer = async (request: Request) => {
  if (request.method === "POST") {
    server.received.push((await request.json()) as Schema<"NewSamples">);

    if (server.refusal !== undefined) {
      return server.refusal();
    }
    server.labels = [...server.labels, "INVENTED-02"];

    return Response.json([], { status: 201 });
  }
  const { pathname } = new URL(request.url);

  if (pathname.endsWith("/taken-sample-labels") && server.taken === undefined) {
    return Response.json(
      { code: ApiErrorCode.Forbidden, message: "for developers", details: [] },
      { status: 403 },
    );
  }
  const answers: Record<string, unknown> = {
    "/api/session": ME,
    "/api/workspaces": [GROUP],
    [`/api/workspaces/${GROUP.id}/taken-sample-labels`]: server.taken,
    [SERIES_PATH]: server.series,
    [`${SERIES_PATH}/matrix`]: {
      series: server.series,
      completion: { done: 0, total: 0, percent: null },
      steps: [],
      samples: server.labels.map(sample),
    } satisfies Schema<"SeriesMatrix">,
  };

  return Response.json(answers[pathname]);
};

const refuseWith = (
  status: number,
  code: ApiErrorCode,
  ...details: Partial<Schema<"ErrorDetail">>[]
) => {
  server.refusal = () =>
    Response.json(
      {
        code,
        message: "for developers",
        details: details.map((detail) => ({
          code: "invented",
          message: "for developers",
          position: null,
          label: null,
          ...detail,
        })),
      },
      { status },
    );
};

beforeEach(() => {
  Object.assign(server, {
    series: SERIES,
    labels: ["INVENTED-01"],
    taken: [],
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
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const open = async (path: string = PATHS.newSamples(SERIES.id)) => {
  await router.navigate(path);
  render(
    <QueryClientProvider client={createQueryClient()}>
      <RouterProvider router={router} />
    </QueryClientProvider>,
  );
};

const type = (field: HTMLElement, value: string) => {
  fireEvent.change(field, { target: { value } });
};

const findParameter = async (name: string) =>
  within(await screen.findByRole("group", { name }));

const press = (name: string) => {
  fireEvent.click(screen.getByRole("button", { name }));
};

/** Three temperatures of one composition. */
const fill = async () => {
  type((await findParameter("x")).getByLabelText(values.from), "0.1");
  const temperature = await findParameter("T_ann, °C");
  type(temperature.getByLabelText(values.from), "400");
  type(temperature.getByLabelText(values.to), "500");
  type(temperature.getByLabelText(values.step), "50");
  type(screen.getByLabelText(samples.labelPattern), "INVENTED-##");
  type(screen.getByLabelText(samples.firstNumber), "2");
};

test("samples are added from the page of the series and appear in its matrix", async () => {
  await open(PATHS.oneSeries(SERIES.id));
  fireEvent.click(
    await screen.findByRole("link", { name: SERIES_STRINGS.addSamples }),
  );
  await fill();

  const grid = await screen.findByRole("grid");
  fireEvent.click(await within(grid).findByRole("button", { name: /450 °C/ }));
  press(STRINGS.submitWithCount(2));

  expect(
    await screen.findByRole("rowheader", { name: /^INVENTED-02/ }),
  ).toBeTruthy();
  expect(router.state.location.pathname).toBe(PATHS.oneSeries(SERIES.id));
  expect(server.received).toEqual([
    {
      label_pattern: "INVENTED-##",
      first_number: 2,
      parameters: [
        { parameter_id: X, values: ["0.1"] },
        { parameter_id: T_ANN, values: ["400", "450", "500"] },
      ],
      left_out: [[0, 1]],
      version: 4,
    },
  ]);
});

test("taken IDs are shown before saving and stop it", async () => {
  server.taken = ["INVENTED-03"];
  await open();
  await fill();

  expect(
    await screen.findByText(samples.taken(["INVENTED-03"], 0)),
  ).toBeTruthy();
  press(STRINGS.submitWithCount(3));
  expect(server.received).toEqual([]);
});

test("someone who may not ask about taken IDs is told so and can save", async () => {
  server.taken = undefined;
  await open();
  await fill();

  expect(await screen.findByText(samples.unchecked)).toBeTruthy();
  press(STRINGS.submitWithCount(3));
  await waitFor(() => {
    expect(server.received).toHaveLength(1);
  });
});

test("an empty form says that there is nothing to add", async () => {
  await open();
  await findParameter("x");
  press(STRINGS.submit);

  expect((await screen.findByRole("alert")).textContent).toBe(
    STRINGS.nothingToAdd,
  );
  await fill();
  expect(screen.queryByRole("alert")).toBeNull();

  press(STRINGS.submitWithCount(3));
  await waitFor(() => {
    expect(server.received).toHaveLength(1);
  });
});

test("a value that the API refuses is marked at its parameter", async () => {
  refuseWith(422, ApiErrorCode.ValidationError, {
    location: ["body", "parameters", 1, "values", 2],
  });
  await open();
  await fill();
  press(STRINGS.submitWithCount(3));

  const parameter = await findParameter("T_ann, °C");
  expect(await parameter.findByText(values.outOfRange)).toBeTruthy();
});

test("after a change by someone else the typed values stay and fit the new version", async () => {
  refuseWith(409, ApiErrorCode.EditConflict);
  await open();
  await fill();
  press(STRINGS.submitWithCount(3));
  const { reload } = SHARED_STRINGS.failedChange.editConflict;
  await screen.findByRole("button", { name: reload });

  server.refusal = undefined;
  server.series = {
    ...SERIES,
    version: 5,
    parameters: SERIES.parameters.map((one) =>
      one.id === X ? { ...one, name: "content" } : one,
    ),
  };
  press(reload);
  expect(document.activeElement).toBe(
    screen.getByRole("button", { name: STRINGS.submitWithCount(3) }),
  );
  await findParameter("content");
  press(STRINGS.submitWithCount(3));

  await waitFor(() => {
    expect(server.received[1]?.version).toBe(5);
  });
  expect(server.received[1]?.parameters).toEqual(
    server.received[0]?.parameters,
  );
});

test("leaving with typed values is asked about", async () => {
  await open();
  await fill();
  fireEvent.click(screen.getByRole("link", { name: STRINGS.cancel }));

  expect(
    await screen.findByRole("alertdialog", {
      name: APP_STRINGS.unsaved.leave.title,
    }),
  ).toBeTruthy();
});

test("who may only view the series gets neither the button nor the form", async () => {
  server.series = { ...SERIES, can_edit: false };
  await open(PATHS.oneSeries(SERIES.id));
  await screen.findByRole("rowheader", { name: /^INVENTED-01/ });
  expect(
    screen.queryByRole("link", { name: SERIES_STRINGS.addSamples }),
  ).toBeNull();
  cleanup();

  await open();
  expect(await screen.findByText(STRINGS.viewer.title)).toBeTruthy();
  expect(screen.queryByRole("group", { name: "x" })).toBeNull();
});

test("a series without parameters says why nothing can be added", async () => {
  server.series = { ...SERIES, parameters: [] };
  await open();

  expect(await screen.findByText(STRINGS.noParameters.title)).toBeTruthy();
});
