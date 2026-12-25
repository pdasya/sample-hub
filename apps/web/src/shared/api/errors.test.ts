import { expect, expectTypeOf, test } from "vitest";

import { ApiErrorCode, toApiError } from "./errors";
import type { components } from "./schema";

test("the enum has every code of the API", () => {
  expectTypeOf<
    Exclude<`${ApiErrorCode}`, "network_error" | "unexpected_response">
  >().toEqualTypeOf<components["schemas"]["ErrorResponse"]["code"]>();
});

test("a code that this version does not know is an unexpected response", async () => {
  const body = { code: "invented_code", message: "", details: [] };

  expect(await toApiError(Response.json(body, { status: 409 }))).toMatchObject({
    status: 409,
    code: ApiErrorCode.UnexpectedResponse,
  });
});
