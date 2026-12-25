// @vitest-environment node
import {
  MutationObserver,
  onlineManager,
  QueryObserver,
} from "@tanstack/react-query";
import { afterEach, describe, expect, expectTypeOf, test, vi } from "vitest";

import { createApi } from "./client";
import { ApiErrorCode } from "./errors";
import { createQueryClient } from "./query-client";

interface InventedSample {
  id: string;
  label: string;
}

/** Invented routes, in the form that openapi-typescript generates. */
interface InventedPaths {
  "/api/samples": {
    get: {
      parameters: { query?: { search?: string } };
      requestBody?: never;
      responses: {
        200: { content: { "application/json": InventedSample[] } };
        default: { content: { "application/json": { code: string } } };
      };
    };
  };
  "/api/samples/{sample_id}": {
    get: {
      parameters: { path: { sample_id: string } };
      requestBody?: never;
      responses: { 200: { content: { "application/json": InventedSample } } };
    };
    patch: {
      parameters: { path: { sample_id: string } };
      requestBody: { content: { "application/json": { label: string } } };
      responses: { 200: { content: { "application/json": InventedSample } } };
    };
    delete: {
      parameters: { path: { sample_id: string } };
      requestBody?: never;
      responses: { 204: { content?: never } };
    };
  };
}

// Outside a browser a request needs an absolute address.
const BASE_URL = "http://api.test";
const SAMPLE: InventedSample = { id: "1", label: "INVENTED-01" };
const CONFLICT = {
  code: ApiErrorCode.EditConflict,
  message: "The sample was changed by someone else",
  details: [],
};

const { apiQuery, apiRequest } = createApi<InventedPaths>(BASE_URL);

const answer = (
  respond: (request: Request) => Response | Promise<Response>,
) => {
  const fetch = vi.fn((request: Request) => Promise.resolve(respond(request)));
  vi.stubGlobal("fetch", fetch);

  return fetch;
};

const loseConnection = () => {
  throw new TypeError("Failed to fetch INVENTED-01");
};

/** A body that breaks off after its first part. */
const brokenBody = () =>
  new ReadableStream<Uint8Array>({
    pull: (controller) => {
      controller.error(new TypeError("terminated"));
    },
  });

const rename = () =>
  apiRequest("patch", "/api/samples/{sample_id}", {
    params: { path: { sample_id: "1" } },
    body: { label: "INVENTED-02" },
  });

afterEach(() => {
  vi.useRealTimers();
  vi.unstubAllGlobals();
});

describe("types", () => {
  test("path, parameters and body are checked, and the answer is known", () => {
    // Only checked by `pnpm typecheck`, never called.
    const calls = () => {
      expectTypeOf(rename()).resolves.toEqualTypeOf<InventedSample>();
      expectTypeOf(
        apiRequest("delete", "/api/samples/{sample_id}", {
          params: { path: { sample_id: "1" } },
        }),
      ).resolves.toEqualTypeOf<undefined>();

      // @ts-expect-error -- no such route
      void apiRequest("get", "/api/sample");
      // @ts-expect-error -- the route has no such method
      void apiRequest("post", "/api/samples");
      // @ts-expect-error -- the parameter is missing
      void apiRequest("get", "/api/samples/{sample_id}");
      void apiRequest("patch", "/api/samples/{sample_id}", {
        params: { path: { sample_id: "1" } },
        // @ts-expect-error -- a field of the wrong type
        body: { label: 1 },
      });
      // @ts-expect-error -- the body is missing
      void apiRequest("patch", "/api/samples/{sample_id}", {
        params: { path: { sample_id: "1" } },
      });
      // @ts-expect-error -- the answer is always read as JSON
      void apiRequest("get", "/api/samples", { parseAs: "blob" });
      // @ts-expect-error -- TanStack Query stops its requests itself
      apiQuery("/api/samples", { signal: AbortSignal.abort() });
      // @ts-expect-error -- an unknown query parameter
      apiQuery("/api/samples", { params: { query: { find: "x" } } });
      // @ts-expect-error -- the parameter is missing
      apiQuery("/api/samples/{sample_id}");
    };

    expect(calls).toBeTypeOf("function");
  });
});

describe("a request", () => {
  test("sends its parameters and its body, and returns the answer", async () => {
    const fetch = answer(() => Response.json(SAMPLE));

    await expect(rename()).resolves.toEqual(SAMPLE);

    const request = fetch.mock.calls[0]?.[0];
    expect(request?.method).toBe("PATCH");
    expect(request?.url).toBe(`${BASE_URL}/api/samples/1`);
    expect(await request?.json()).toEqual({ label: "INVENTED-02" });
  });

  test("an answer without content is not a failure", async () => {
    answer(() => new Response(null, { status: 204 }));

    await expect(
      apiRequest("delete", "/api/samples/{sample_id}", {
        params: { path: { sample_id: "1" } },
      }),
    ).resolves.toBeUndefined();
  });

  test("an error of the API keeps its code and status", async () => {
    answer(() => Response.json(CONFLICT, { status: 409 }));

    await expect(rename()).rejects.toMatchObject({
      name: "ApiError",
      status: 409,
      code: ApiErrorCode.EditConflict,
    });
  });

  test.each([
    ["text of a proxy", 502, "Bad Gateway"],
    ["JSON of another form", 404, '{"detail":"Not Found"}'],
    ["a page instead of JSON", 201, "<html>"],
    ["an empty answer", 200, ""],
  ])("%s is an unexpected response", async (_, status, body) => {
    answer(() => new Response(body, { status }));

    await expect(rename()).rejects.toMatchObject({
      status,
      code: ApiErrorCode.UnexpectedResponse,
    });
  });

  test.each([
    ["before the answer", loseConnection],
    ["within the answer", () => new Response(brokenBody())],
    ["within an error", () => new Response(brokenBody(), { status: 500 })],
  ])("a connection lost %s is a network error", async (_, respond) => {
    answer(respond);

    const error = await rename().catch((caught: unknown) => caught);

    expect(error).toMatchObject({ status: 0, code: ApiErrorCode.NetworkError });
    expect((error as Error).message).not.toContain("INVENTED-01");
  });

  test("a body that cannot be sent is not a lost connection", async () => {
    const fetch = answer(() => Response.json(SAMPLE));
    const label = 1n as unknown as string;

    await expect(
      apiRequest("patch", "/api/samples/{sample_id}", {
        params: { path: { sample_id: "1" } },
        body: { label },
      }),
    ).rejects.toBeInstanceOf(TypeError);

    expect(fetch).not.toHaveBeenCalled();
  });

  test("a stopped request is not a failure of the connection", async () => {
    const stop = new AbortController();
    answer((request) => {
      stop.abort();
      request.signal.throwIfAborted();

      return Response.json([]);
    });

    await expect(
      apiRequest("get", "/api/samples", { signal: stop.signal }),
    ).rejects.toMatchObject({ name: "AbortError" });
  });
});

describe("a query", () => {
  const load = () =>
    createQueryClient().fetchQuery({
      ...apiQuery("/api/samples", { params: { query: { search: "x" } } }),
      retryDelay: 0,
    });

  test("its key holds the path and the parameters", () => {
    expect(apiQuery("/api/samples").queryKey).toEqual(["/api/samples"]);
    expect(
      apiQuery("/api/samples", { params: { query: { search: "x" } } }).queryKey,
    ).toEqual(["/api/samples", { params: { query: { search: "x" } } }]);
  });

  test("sends its parameters and can be stopped", async () => {
    const fetch = answer(() => Response.json([SAMPLE]));

    await expect(load()).resolves.toEqual([SAMPLE]);

    expect(fetch.mock.calls[0]?.[0].url).toBe(
      `${BASE_URL}/api/samples?search=x`,
    );
  });

  test.each([
    ["a lost connection", loseConnection, 2],
    ["a proxy without the API", () => new Response("", { status: 502 }), 2],
    ["a refusal", () => Response.json(CONFLICT, { status: 403 }), 1],
    ["an error of the server", () => new Response("", { status: 500 }), 1],
  ])("after %s", async (_, respond, requests) => {
    const fetch = answer(respond);

    await expect(load()).rejects.toThrow();

    expect(fetch).toHaveBeenCalledTimes(requests);
  });
});

describe("without a connection", () => {
  afterEach(() => {
    onlineManager.setOnline(true);
  });

  test("a query fails at once instead of waiting in silence", async () => {
    answer(loseConnection);
    onlineManager.setOnline(false);
    const observer = new QueryObserver(createQueryClient(), {
      ...apiQuery("/api/samples"),
      retry: false,
    });
    const stop = observer.subscribe(() => undefined);

    await vi.waitFor(() => {
      expect(observer.getCurrentResult().error).toMatchObject({
        code: ApiErrorCode.NetworkError,
      });
    });
    stop();
  });

  test("a change is sent once, and not again when the connection is back", async () => {
    const fetch = answer(loseConnection);
    onlineManager.setOnline(false);
    const queryClient = createQueryClient();
    queryClient.mount();
    const change = new MutationObserver(queryClient, { mutationFn: rename });

    await expect(change.mutate()).rejects.toMatchObject({
      code: ApiErrorCode.NetworkError,
    });
    onlineManager.setOnline(true);
    await queryClient.resumePausedMutations();

    expect(fetch).toHaveBeenCalledOnce();
    queryClient.unmount();
  });
});
