import { queryOptions } from "@tanstack/react-query";
import createClient, {
  type FetchResponse,
  type MaybeOptionalInit,
  type Middleware,
} from "openapi-fetch";

import { networkError, toApiError, unexpectedResponse } from "./errors";
import type { paths } from "./schema";

type HttpMethod = "get" | "post" | "put" | "patch" | "delete";

type PathsWith<Paths, Method extends HttpMethod> = {
  [Path in keyof Paths]: Paths[Path] extends Record<Method, object>
    ? Path
    : never;
}[keyof Paths] &
  string;

/** Parameters and body of a route, and the usual options of `fetch`. */
type InitOf<Route, Method extends HttpMethod> = MaybeOptionalInit<
  Route,
  Method & keyof Route
>;

/** Can be left out only if the route needs neither a parameter nor a body. */
type InitArgument<Init> = undefined extends Init ? [init?: Init] : [init: Init];

type AnswerOf<Route, Method extends HttpMethod> =
  FetchResponse<
    Route[Method & keyof Route] & Record<string, unknown>,
    object,
    `${string}/${string}`
  > extends infer Result
    ? Result extends { data: infer Data; error?: never }
      ? Data
      : never
    : never;

const throwErrors: Middleware = {
  onResponse: async ({ response }) => {
    if (!response.ok) {
      throw await toApiError(response);
    }

    return undefined;
  },
};

/** The generated types of the API are `Paths`. Tests pass invented ones and an absolute address. */
export const createApi = <Paths extends object>(baseUrl = "") => {
  const client = createClient<Record<string, Record<HttpMethod, object>>>({
    baseUrl,
    // Looked up at each call, so that a test can replace it.
    fetch: (request) => globalThis.fetch(request),
  });
  client.use(throwErrors);

  const send = async (method: HttpMethod, path: string, init?: object) => {
    let result: { data?: unknown; response: Response };
    try {
      result = await client.request(method as "get", path, { ...init });
    } catch (error) {
      if (error instanceof SyntaxError) {
        throw unexpectedResponse(200);
      }

      // `fetch` reports a lost connection as a TypeError, also while the body arrives.
      throw error instanceof TypeError ? networkError() : error;
    }
    const { data, response } = result;

    if (data === undefined && response.status !== 204) {
      throw unexpectedResponse(response.status);
    }

    return data;
  };

  /**
   * The answer to one request, which is sent once. Fails with an `ApiError`, except when its
   * `signal` stopped it.
   */
  const apiRequest = async <
    Method extends HttpMethod,
    Path extends PathsWith<Paths, Method>,
  >(
    method: Method,
    path: Path,
    ...[init]: InitArgument<InitOf<Paths[Path], Method>>
  ) => (await send(method, path, init)) as AnswerOf<Paths[Path], Method>;

  /**
   * One line for a screen: `useQuery(apiQuery("/api/ready"))`. It takes only routes that read,
   * because a query is repeated by itself.
   */
  const apiQuery = <Path extends PathsWith<Paths, "get">>(
    path: Path,
    ...args: InitArgument<InitOf<Paths[Path], "get">>
  ) =>
    queryOptions({
      queryKey: [path, ...args] as const,
      queryFn: async ({ signal }) =>
        (await send("get", path, { ...args[0], signal })) as AnswerOf<
          Paths[Path],
          "get"
        >,
    });

  return { apiQuery, apiRequest };
};

export const { apiQuery, apiRequest } = createApi<paths>();
