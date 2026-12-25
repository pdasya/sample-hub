import type { components } from "./schema";

export type { paths } from "./schema";

/** A type of the API by its name in the OpenAPI description, such as `Schema<"Readiness">`. */
export type Schema<Name extends keyof components["schemas"]> =
  components["schemas"][Name];
