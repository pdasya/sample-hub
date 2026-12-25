# Types and API Requests

Where type definitions and API requests go. TanStack Query patterns are in
`references/tanstack-query.md`.

## Type definitions

### Where to define types

The location of type definitions follows the same rules as any other code:

| Type scope | Location |
| --- | --- |
| API response/request shapes | Generated from OpenAPI in `shared/api/` |
| Types for a specific entity's domain model | `entities/<name>/model/<name>.ts` |
| Types used only within one page | `pages/<name>/model/<name>.ts` |
| Types used only within one feature | `features/<name>/model/<name>.ts` |
| Generic utility types (e.g., `Nullable<T>`) | Purpose-named files in `shared/lib/` (e.g., `shared/lib/nullable.ts`) |

Per Rule 4-4 (domain-based file naming), avoid grouping all types in
`types.ts` or `utils.ts`. A file named `types.ts` cannot answer "types
for what?" without inspection; a file named `product.ts` can.

## API request handling

### Basic pattern: API calls in the consuming slice

```typescript
// pages/product-detail/api/fetch-product.ts
import { apiClient, type ProductDTO } from "@/shared/api";

export const fetchProduct = (id: string): Promise<ProductDTO> =>
  apiClient.get(`/products/${id}`).then((r) => r.data);
```

### Request placement rule

Two questions decide where a request function goes. Ask them in order.

**Question 1: does one consumer own this request, or is it genuinely
shared?**

One consumer means the request stays with that consumer. This is the
pages-first rule applied to `api/` segments.

- Data fetching for a single page (e.g., dashboard stats) →
  `pages/<name>/api/`
- An action owned by a single feature (e.g., `toggleLike`) →
  `features/<name>/api/`

Genuinely shared between consumers: continue to question 2.

**Question 2: does the request carry domain rules?**

Domain rules are permission checks, status transitions, derived
calculations, or a model the frontend composes from several responses.
Knowing a resource's URL and response shape is not a domain rule.

- No domain rules → `shared/api/`. Plain resource access is
  infrastructure no matter how many slices call it. Generic CRUD belongs
  here.
- Domain rules → `entities/<name>/api/`, once the boundary is stable.

A `getUserById` that only wraps `GET /users/:id` stays in `shared/api/`
even when every page calls it. If it resolves the caller's permissions
first, ask who owns that rule: an established user domain puts it in
`entities/user/api/`, while a rule that only one screen applies stays with
that page or feature.

> **Where this comes from.** The official API requests guide defaults
> request functions to `shared/api` or the consuming slice's `api`
> segment, and warns against placing API calls in `entities` prematurely.
> Question 2 follows that advice. Existing code placed under an earlier
> reading is still not a violation: a request function already sitting in
> `entities/<name>/api/` without domain rules keeps working. Relocate it
> when you are already changing that slice, or when the entity has no
> other reason to exist. Do not sweep a repository to move these
> functions.
