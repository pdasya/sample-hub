import type { Schema } from "@shared/api";

/** In the order in which they are offered. What each one may do is decided by the API. */
export const ROLES = [
  "owner",
  "editor",
  "viewer",
] as const satisfies readonly Schema<"Role">[];
