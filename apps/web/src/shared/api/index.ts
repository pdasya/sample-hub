import type { components } from "./schema";

export { apiQuery, apiRequest } from "./client";
export { ApiError, ApiErrorCode, hasCode, readDetails } from "./errors";
export { createQueryClient } from "./query-client";
export type { paths } from "./schema";
export { sessionQuery, startSession } from "./session";
export { useWorkspace, workspacesQuery } from "./workspaces";

/** A type of the API by its name in the OpenAPI description, such as `Schema<"Readiness">`. */
export type Schema<Name extends keyof components["schemas"]> =
  components["schemas"][Name];
