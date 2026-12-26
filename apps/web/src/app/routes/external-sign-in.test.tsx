import { QueryClientProvider } from "@tanstack/react-query";
import {
  act,
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { StrictMode } from "react";
import { RouterProvider } from "react-router/dom";
import { afterEach, beforeEach, expect, test, vi } from "vitest";

import { EXTERNAL_SIGN_IN_STRINGS } from "@features/external-sign-in/config/strings";
import { EXTERNAL_STEP_STRINGS } from "@pages/external-sign-in/config/strings";
import { SIGN_IN_STRINGS } from "@pages/sign-in/config/strings";
import { SIGN_UP_STRINGS } from "@pages/sign-up/config/strings";
import { ApiErrorCode, createQueryClient, type Schema } from "@shared/api";
import { PATHS, SHARED_STRINGS, workspacePaths } from "@shared/config";
import { leaveTo } from "@shared/lib/leave-to";

import { router } from "./router";

vi.mock("@shared/lib/leave-to", () => ({ leaveTo: vi.fn() }));

// Node's Request, unlike the browser's, does not know the address of the page. The API client takes
// it over when it is created, so this comes before the imports.
vi.hoisted(() => {
  const NodeRequest = globalThis.Request;
  globalThis.Request = new Proxy(NodeRequest, {
    construct: (_, [url, init]: [string, RequestInit?]) =>
      new NodeRequest(new URL(url, "http://hub.test"), init),
  });
});

const API = "/api/external-sign-in";
const GOOGLE_URL = "https://accounts.google.com/invented";
const ANSWER_PATH = "/sign-in/google?state=invented-state&code=invented-code";
const ORCID_ANSWER_PATH =
  "/sign-in/orcid?state=invented-state&code=invented-code";
const EMAIL = "person@example.com";
const GOOGLE_BUTTON = EXTERNAL_SIGN_IN_STRINGS.continueWith("Google");
const PERSON = SHARED_STRINGS.person;
const CODE_STRINGS = SHARED_STRINGS.emailCode;
const { address, link, noPassword, failed } = EXTERNAL_STEP_STRINGS;
const PERSONAL: Schema<"WorkspaceSummary"> = {
  id: "00000000-0000-0000-0000-0000000000a1",
  is_personal: true,
  name: null,
  version: 1,
  role: "owner",
  can_manage: false,
};
const HOME = workspacePaths(PERSONAL.id).home;
const SIGNED_IN: Schema<"SignedInStep"> = {
  step: "signed_in",
  account: {
    id: "00000000-0000-0000-0000-000000000001",
    name: "Invented Person",
    email: EMAIL,
  },
};
const ENTER_CODE: Schema<"EnterCodeStep"> = {
  step: "enter_code",
  email: EMAIL,
};
const ENTER_ADDRESS: Schema<"EnterAddressStep"> = {
  step: "enter_address",
  name: "Invented Person",
};
const LINK: Schema<"LinkAccountStep"> = {
  step: "link_account",
  email: EMAIL,
  has_password: true,
};

const refusal = (status: number, code: ApiErrorCode) =>
  Response.json({ code, message: "for developers", details: [] }, { status });

/** Stands in for the API. `answers` holds what a path answers next. */
const server = {
  isSignedIn: false,
  providers: ["google"],
  answers: new Map<string, () => Response | Promise<Response>>(),
  received: [] as { path: string; body: unknown }[],
};

const answerGet = (path: string) => {
  if (path === `${API}/providers`) {
    return Response.json({ providers: server.providers });
  }

  if (!server.isSignedIn) {
    return refusal(401, ApiErrorCode.NotSignedIn);
  }

  return Response.json(
    path === "/api/workspaces" ? [PERSONAL] : SIGNED_IN.account,
  );
};

const answer = async (request: Request): Promise<Response> => {
  const path = new URL(request.url).pathname;

  if (request.method === "GET") {
    return answerGet(path);
  }
  const text = await request.text();
  server.received.push({
    path,
    body: text === "" ? undefined : JSON.parse(text),
  });
  const response =
    (await server.answers.get(path)?.()) ?? Response.json(SIGNED_IN);
  const body: unknown =
    response.status === 204 ? undefined : await response.clone().json();

  if ((body as { step?: string } | undefined)?.step === "signed_in") {
    server.isSignedIn = true;
  }

  return response;
};

beforeEach(() => {
  Object.assign(server, {
    isSignedIn: false,
    providers: ["google"],
    answers: new Map([
      [API, () => Response.json({ authorization_url: GOOGLE_URL })],
      [`${API}/code`, () => new Response(null, { status: 204 })],
    ]),
    received: [],
  });
  sessionStorage.clear();
  vi.mocked(leaveTo).mockClear();
  vi.stubGlobal("fetch", answer);
  vi.stubGlobal("matchMedia", () => new EventTarget());
  vi.stubGlobal("scrollTo", vi.fn());
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const show = async (address: string, state?: object) => {
  await router.navigate(address, { state });
  // As in the browser: in development React runs every effect twice.
  render(
    <StrictMode>
      <QueryClientProvider client={createQueryClient()}>
        <RouterProvider router={router} />
      </QueryClientProvider>
    </StrictMode>,
  );
};

const click = async (name: string) => {
  fireEvent.click(await screen.findByRole("button", { name }));
};
const fill = async (label: string, value: string) => {
  fireEvent.change(await screen.findByLabelText(label), { target: { value } });
};
const expectPath = (path: string) =>
  waitFor(() => {
    expect(router.state.location.pathname).toBe(path);
  });
const bodiesOf = (path: string) =>
  server.received.filter((sent) => sent.path === path).map(({ body }) => body);

test.each([PATHS.signIn, PATHS.signUp])(
  "the button on %s leads to Google and back to where the person was going",
  async (path) => {
    const returnPath = workspacePaths(PERSONAL.id).series;
    await show(path, { returnPath, email: "" });

    await click(GOOGLE_BUTTON);

    await waitFor(() => {
      expect(leaveTo).toHaveBeenCalledWith(GOOGLE_URL);
    });
    expect(bodiesOf(API)).toEqual([{ provider: "google" }]);

    cleanup();
    await show(ANSWER_PATH);
    await expectPath(returnPath);
    expect(bodiesOf(`${API}/answer`)).toEqual([
      { provider: "google", code: "invented-code", state: "invented-state" },
    ]);
  },
);

test.each([
  [PATHS.signIn, SIGN_IN_STRINGS.submit],
  [PATHS.signUp, SIGN_UP_STRINGS.submit],
])("without a connected service %s has only the form", async (path, submit) => {
  server.providers = [];

  await show(path);

  expect(await screen.findByRole("button", { name: submit })).toBeTruthy();
  expect(screen.queryByText(EXTERNAL_SIGN_IN_STRINGS.orWithEmail)).toBeNull();
  expect(screen.queryByRole("button", { name: GOOGLE_BUTTON })).toBeNull();
});

test("a start that fails says so and can be repeated", async () => {
  server.answers.set(API, () => refusal(500, ApiErrorCode.InternalError));
  await show(PATHS.signIn);

  await click(GOOGLE_BUTTON);

  expect((await screen.findByRole("alert")).textContent).toContain(
    EXTERNAL_SIGN_IN_STRINGS.failed.other.title,
  );
  expect(leaveTo).not.toHaveBeenCalled();
});

test("cancelling at Google leads to the sign-in screen and says so", async () => {
  await show("/sign-in/google?error=access_denied&state=invented-state");

  expect((await screen.findByRole("alert")).textContent).toContain(
    EXTERNAL_SIGN_IN_STRINGS.failed.cancelled.title,
  );
  expect(router.state.location.pathname).toBe(PATHS.signIn);
  expect(server.received).toEqual([]);
});

test.each([
  [410, ApiErrorCode.ExternalSignInEnded, "ended"],
  [502, ApiErrorCode.ProviderFailed, "other"],
  [429, ApiErrorCode.TooManyAttempts, "tooManyEmails"],
  [422, ApiErrorCode.ValidationError, "other"],
] as const)(
  "an answer refused with %i %s leads to the sign-in screen",
  async (status, code, text) => {
    server.answers.set(`${API}/answer`, () => refusal(status, code));

    await show(ANSWER_PATH);

    expect((await screen.findByRole("alert")).textContent).toContain(
      EXTERNAL_SIGN_IN_STRINGS.failed[text].title,
    );
    expect(router.state.location.pathname).toBe(PATHS.signIn);
    expect(router.state.location.search).toBe("");
  },
);

test("an address that Google does not vouch for is confirmed with a code", async () => {
  server.answers.set(`${API}/answer`, () => Response.json(ENTER_CODE));
  await show(ANSWER_PATH);
  expect(await screen.findByText(EMAIL)).toBeTruthy();

  await click(CODE_STRINGS.sendNew);
  expect(await screen.findByText(CODE_STRINGS.newCodeSent)).toBeTruthy();
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);

  await expectPath(HOME);
  expect(bodiesOf(`${API}/confirmation`)).toEqual([{ code: "482913" }]);
});

test("a sign-in that ended while the code was awaited starts again", async () => {
  server.answers.set(`${API}/answer`, () => Response.json(ENTER_CODE));
  server.answers.set(`${API}/confirmation`, () =>
    refusal(410, ApiErrorCode.ExternalSignInEnded),
  );
  await show(ANSWER_PATH);
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);

  await click(failed.ended.action);

  await expectPath(PATHS.signIn);
});

test("an address with an account asks for its password and then links it", async () => {
  server.answers.set(`${API}/answer`, () => Response.json(ENTER_CODE));
  server.answers.set(`${API}/confirmation`, () => Response.json(LINK));
  server.answers.set(`${API}/link`, () =>
    refusal(401, ApiErrorCode.WrongCredentials),
  );
  await show(ANSWER_PATH);
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);

  await click(link.submit("Google"));
  expect(await screen.findByText(link.passwordMissing)).toBeTruthy();
  await fill(link.password, "wrong");
  await click(link.submit("Google"));
  expect(await screen.findByText(failed.wrongPassword.title)).toBeTruthy();
  expect(router.state.location.pathname).toBe(PATHS.finishExternalSignIn);

  server.answers.delete(`${API}/link`);
  await fill(link.password, "an invented phrase");
  await click(link.submit("Google"));

  await expectPath(HOME);
  expect(bodiesOf(`${API}/link`)).toEqual([
    { email: EMAIL, password: "wrong" },
    { email: EMAIL, password: "an invented phrase" },
  ]);
});

test("an account without a password is not asked for one", async () => {
  server.answers.set(`${API}/answer`, () =>
    Response.json({ ...LINK, has_password: false }),
  );
  await show(ANSWER_PATH);

  expect(await screen.findByText(noPassword.explanation(EMAIL))).toBeTruthy();
  expect(screen.queryByLabelText(link.password)).toBeNull();
  await click(noPassword.action);
  await expectPath(PATHS.signIn);
});

test("the page for the last step means nothing without one", async () => {
  await show(PATHS.finishExternalSignIn);

  await expectPath(PATHS.signIn);
});

test("an address of an unknown service is not taken for an answer", async () => {
  await show("/sign-in/invented?state=invented-state&code=invented-code");

  await expectPath(PATHS.signIn);
  expect(server.received).toEqual([]);
});

/** An answer that comes only when the test lets it. */
const holdAnswer = (path: string, body: object) => {
  let resolve: (answer: Response) => void = () => undefined;
  const promise = new Promise<Response>((settle) => {
    resolve = settle;
  });
  server.answers.set(path, () => promise);

  return async () => {
    await act(async () => {
      resolve(Response.json(body));
      await promise;
      // Long enough for the page to act on the answer.
      await new Promise((done) => {
        setTimeout(done, 20);
      });
    });
  };
};

test("a start answered after the person has left the page leads nowhere", async () => {
  const answerNow = holdAnswer(API, { authorization_url: GOOGLE_URL });
  await show(PATHS.signIn);
  await click(GOOGLE_BUTTON);
  await waitFor(() => {
    expect(bodiesOf(API)).toHaveLength(1);
  });

  await act(() => router.navigate(PATHS.resetPassword));
  await answerNow();

  expect(leaveTo).not.toHaveBeenCalled();
});

test("a code answered after the person has left the page does not pull them back", async () => {
  server.answers.set(`${API}/answer`, () => Response.json(ENTER_CODE));
  const answerNow = holdAnswer(`${API}/confirmation`, LINK);
  await show(ANSWER_PATH);
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);
  await waitFor(() => {
    expect(bodiesOf(`${API}/confirmation`)).toHaveLength(1);
  });

  await act(() => router.navigate(PATHS.signIn));
  await answerNow();

  expect(router.state.location.pathname).toBe(PATHS.signIn);
});

/** Leads to the form for the address, as ORCID answers. */
const showAddressForm = async (step = ENTER_ADDRESS) => {
  server.answers.set(`${API}/answer`, () => Response.json(step));
  server.answers.set(`${API}/address`, () => Response.json(ENTER_CODE));
  await show(ORCID_ANSWER_PATH);
};
const nameField = async () =>
  (await screen.findByLabelText<HTMLInputElement>(PERSON.name)).value;

test("without an address from ORCID the person enters one and confirms it", async () => {
  await showAddressForm();
  expect(await nameField()).toBe("Invented Person");
  expect(document.activeElement).toBe(screen.getByLabelText(PERSON.email));

  await fill(PERSON.email, ` ${EMAIL} `);
  await click(address.submit);
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);

  await expectPath(HOME);
  expect(bodiesOf(`${API}/answer`)).toEqual([
    { provider: "orcid", code: "invented-code", state: "invented-state" },
  ]);
  expect(bodiesOf(`${API}/address`)).toEqual([
    { name: "Invented Person", email: EMAIL },
  ]);
  expect(bodiesOf(`${API}/confirmation`)).toEqual([{ code: "482913" }]);
});

test("a hidden name is entered as well", async () => {
  await showAddressForm({ ...ENTER_ADDRESS, name: null });
  expect(await nameField()).toBe("");
  expect(document.activeElement).toBe(screen.getByLabelText(PERSON.name));

  await click(address.submit);

  expect(await screen.findByText(PERSON.nameMissing)).toBeTruthy();
  expect(screen.getByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
  expect(bodiesOf(`${API}/address`)).toEqual([]);
});

test("a wrong address can be replaced from the page with the code", async () => {
  await showAddressForm();
  await fill(PERSON.name, "Another Name");
  await fill(PERSON.email, "typo@example.com");
  await click(address.submit);

  await click(CODE_STRINGS.changeEmail);

  expect(await nameField()).toBe("Another Name");
  // Nothing was corrected, so the code that was sent still counts.
  await click(address.submit);
  await click(CODE_STRINGS.changeEmail);
  await fill(PERSON.email, EMAIL);
  await click(address.submit);
  expect(await screen.findByLabelText(CODE_STRINGS.label)).toBeTruthy();
  expect(bodiesOf(`${API}/address`)).toEqual([
    { name: "Another Name", email: "typo@example.com" },
    { name: "Another Name", email: EMAIL },
  ]);
});

test("an address that the API refuses is shown at its field", async () => {
  await showAddressForm();
  server.answers.set(`${API}/address`, () =>
    Response.json(
      {
        code: ApiErrorCode.ValidationError,
        message: "for developers",
        details: [
          { location: ["body", "email"], code: "string_pattern", message: "" },
        ],
      },
      { status: 422 },
    ),
  );
  await fill(PERSON.email, EMAIL);
  await click(address.submit);

  expect(await screen.findByText(SHARED_STRINGS.emailInvalid)).toBeTruthy();
  expect(screen.queryByRole("alert")).toBeNull();
});

test.each([
  [
    429,
    ApiErrorCode.TooManyAttempts,
    SHARED_STRINGS.tooManyEmails.title,
    address.submit,
  ],
  [
    410,
    ApiErrorCode.ExternalSignInEnded,
    failed.ended.title,
    failed.ended.action,
  ],
])(
  "an address refused with %i %s says what to do",
  async (status, code, title, action) => {
    await showAddressForm();
    server.answers.set(`${API}/address`, () => refusal(status, code));
    await fill(PERSON.email, EMAIL);
    await click(address.submit);

    expect(await screen.findByText(title)).toBeTruthy();
    expect(screen.getByRole("button", { name: action })).toBeTruthy();
  },
);

test("a sign-in that ended on the page with the code leads to the sign-in screen", async () => {
  await showAddressForm();
  await fill(PERSON.email, EMAIL);
  await click(address.submit);
  server.answers.set(`${API}/confirmation`, () =>
    refusal(410, ApiErrorCode.ExternalSignInEnded),
  );
  await fill(CODE_STRINGS.label, "482913");
  await click(CODE_STRINGS.submit);

  await click(failed.ended.action);

  await expectPath(PATHS.signIn);
});
