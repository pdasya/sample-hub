import type { Schema } from "@shared/api";

import { MEMBERS_STRINGS } from "./strings";

/** In the order in which they are offered. What each one may do is decided by the API. */
export const ROLES = Object.keys(
  MEMBERS_STRINGS.roleAccess,
) as Schema<"Role">[];
