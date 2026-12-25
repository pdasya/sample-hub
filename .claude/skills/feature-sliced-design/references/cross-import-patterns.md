# Cross-Import Resolution Patterns

How to resolve cross-imports between slices on the same layer. Rule 4-3
disallows them, so remove the dependency by changing a boundary or a
composition. Strategies A to C do that. `@x` is an exception that needs the
maintainer's agreement.

## What is a cross-import?

A cross-import is an import between different slices within the same layer.
For example:

- importing `features/apply-coupon` from `features/add-to-cart`
- importing `widgets/sidebar` from `widgets/header`

The `shared` and `app` layers do not have slices, so imports within those
layers are not cross-imports.

## Why is this a code smell?

Cross-imports blur domain boundaries and introduce implicit dependencies.
Four concrete problems:

1. **Unclear ownership and responsibility.** When `cart` imports from
   `product`, it becomes unclear which slice owns the shared logic. A
   change to `product`'s public contract now forces a change in `cart`,
   and a deep import couples `cart` to `product`'s internals as well.
   This makes bugs harder to localize and code harder to reason about.
2. **Reduced isolation and testability.** A core benefit of sliced
   architecture is that a slice can be read, changed, and tested with
   little knowledge of its siblings. Cross-imports break that. Testing
   `cart` now requires setting up `product`, and a change in one slice
   can fail tests in another.
3. **Increased cognitive load.** Working on `cart` now requires accounting
   for how `product` is structured. As cross-imports accumulate, tracing
   the impact of a change requires following more code across slice
   boundaries.
4. **Path to circular dependencies.** Cross-imports often start as one-way
   dependencies but evolve into bidirectional ones (A imports B, B imports
   A). This locks slices together and makes refactoring increasingly costly.

## Entities layer: prefer boundary merge over @x

Cross-imports in `entities` are usually caused by splitting entities too
granularly. Before reaching for `@x`, consider whether the boundaries should
be merged instead.

The `@x` notation is available as a dedicated cross-import surface for
`entities`, but it should be treated as a **last resort**, a **necessary
compromise**, not a recommended approach. Think of `@x` as an explicit
gateway for unavoidable domain references, not a general-purpose reuse
mechanism. Overuse locks entity boundaries together and makes refactoring
more costly over time.

### How @x works (when boundary merge is genuinely impossible)

Each entity exposes a special `@x/` directory containing files named after
the consuming entity. This makes the cross-import explicit and auditable.

**Direction rule:** in the path `entities/A/@x/B`, **A is the producer and
B is the consumer**. Read it as "A crossed with B": the file `A/@x/B.ts`
is the public API that A exposes specifically for B. So in the example
below, `entities/user/@x/order.ts` is what `user` exposes to `order`, and
`order` imports from it.

```text
entities/
  user/
    @x/
      order.ts          ← Exposed specifically for the order entity
    model/
      user.ts
    index.ts
  order/
    model/
      order-summary.ts  ← Imports from user/@x/order
    index.ts
```

```typescript
// entities/user/@x/order.ts: exposes only what order needs
export { getUserDisplayName } from "../model/user";

// entities/order/model/order-summary.ts
import { getUserDisplayName } from "@/entities/user/@x/order";
```

### Rules when using @x

1. Document why `@x` is needed and why merging boundaries does not apply.
2. Review periodically. Requirements change and `@x` may become unnecessary.
3. Minimize the surface area of `@x` exports.
4. Only between entities. Features and widgets should use Strategy C
   below, not `@x`.

## Features and widgets: three strategies

The strategies are listed in preferred order, but each fits different
situations.

### Strategy A: slice merge

If two slices are not truly independent and always change together, merge
them into a single larger slice.

```text
// Before: two features that always change together
features/edit-profile/
features/edit-profile-privacy/

// After: one cohesive feature
features/edit-profile/
  ui/
    edit-profile-form.tsx
    privacy-fields.tsx
  model/
    edit-profile.ts
    privacy.ts
  index.ts
```

If two slices keep cross-importing each other and effectively move as one
unit, they are likely one feature in practice. Merging is often the simpler
and cleaner choice.

### Strategy B: move a shared domain responsibility into an entity

If multiple features share a domain rule or domain state, move that
responsibility into the entity that owns it. Key principles:

- What moves down is an established domain responsibility, not feature UI
  or user-flow orchestration.
- Interaction-specific UI and workflow logic stay in `features`.
- Features import that responsibility through the entity's public API.

For example, if `features/add-to-cart` and `features/buy-now` both need
the rule for whether a product can be purchased, that rule belongs to the
product domain, while each button remains its own user action.

```text
entities/
  product/
    model/
      can-purchase.ts     ← the shared domain rule
    index.ts

features/
  add-to-cart/
    ui/add-to-cart-button.tsx
    model/add-to-cart.ts  ← imports canPurchase from @/entities/product
    index.ts
  buy-now/
    ui/buy-now-button.tsx
    model/buy-now.ts      ← imports the same canPurchase
    index.ts
```

### Strategy C: compose from an upper layer (IoC)

When several lower-layer modules have to take part in one composition,
assemble them in a layer above all of them. A page can import multiple
features and entities to compose a screen, and components can be passed
through props or children where that helps. One feature does not import
another.

Instead of connecting slices within the same layer via cross-imports,
compose them at a higher level (`pages` or `app`). The upper layer assembles
and connects the slices; the slices themselves do not know about each other.

Common Inversion of Control techniques:

- **Render props (React)**: pass components or render functions as props.
- **Dependency injection**: pass dependencies through props or context.

#### Basic composition (React)

```typescript
// features/follow-user/index.ts
export { FollowButton } from "./ui/follow-button";

// features/report-user/index.ts
export { ReportUserButton } from "./ui/report-user-button";

// pages/profile/ui/profile-page.tsx
import { FollowButton } from "@/features/follow-user";
import { ReportUserButton } from "@/features/report-user";

export const ProfilePage = ({ userId }) => (
  <div>
    <FollowButton userId={userId} />
    <ReportUserButton userId={userId} />
  </div>
);
```

Following and reporting are two user actions that happen to sit on one
screen. Neither knows the other exists; the page puts them there.

#### Render props (React)

When one feature's UI has to place another feature's control inside it,
use a render prop to invert the dependency:

```typescript
// features/manage-wishlist/ui/wishlist-items.tsx
// RemoveButton is this feature's own ui/, not a cross-import.
interface WishlistItemsProps {
  items: WishlistItem[];
  renderAddToCart?: (productId: string) => React.ReactNode;
}

export const WishlistItems = ({ items, renderAddToCart }: WishlistItemsProps) => (
  <ul>
    {items.map((item) => (
      <li key={item.id}>
        <span>{item.title}</span>
        <RemoveButton itemId={item.id} />
        {renderAddToCart?.(item.productId)}
      </li>
    ))}
  </ul>
);

// pages/wishlist/ui/wishlist-page.tsx
import { WishlistItems } from "@/features/manage-wishlist";
import { AddToCartButton } from "@/features/add-to-cart";

export const WishlistPage = () => (
  <WishlistItems
    items={items}
    renderAddToCart={(productId) => <AddToCartButton productId={productId} />}
  />
);
```

`manage-wishlist` never imports `add-to-cart`. It leaves a hole per row,
and the page fills it.

## Decision flow for AI agents

```text
Two slices on the same layer need to share code.
  │
  ├─ ENTITIES layer?
  │   ├─ Are they one cohesive domain boundary?
  │   │   └─ YES → Merge. Stop.
  │   ├─ Does either entity really need to know the other, or can a
  │   │  page or feature hold both?
  │   │   └─ Compose above them. Stop.
  │   ├─ Is the shared part business-neutral infrastructure?
  │   │   └─ YES → Move that part to shared/. Stop.
  │   └─ Boundaries must stay separate and the domain dependency is real?
  │       └─ Raise it: @x needs the maintainer's agreement.
  │
  └─ FEATURES or WIDGETS layer?
      ├─ Strategy A: Do they always change together?
      │   └─ YES → Merge slices.
      │
      ├─ Strategy B: Is the shared part domain-only logic?
      │   └─ YES → Push down to entities. Keep UI in features.
      │
      ├─ Strategy C: Can the connection be assembled by a higher layer?
      │   └─ YES → Compose in pages or app via render props, slots, or DI.
      │
      └─ None of them fits?
          └─ Stop and raise it with the maintainer.
```

## Anti-patterns

- **Reaching for `@x` in features or widgets.** `@x` is for entities only.
  Use Strategy C (compose) instead.
- **Treating `@x` as a clean solution.** It is a compromise. If you find
  yourself adding multiple `@x` files between the same entities, the
  boundaries are probably wrong. Merge them.
- **Bidirectional cross-imports.** A imports B and B imports A says the
  boundaries or the composition are wrong. Re-check whether the slices are
  one boundary, whether the shared part belongs lower, or whether the
  composition should move up.

## See also

- `references/excessive-entities.md`: prevent the conditions that lead to
  entity-layer cross-imports in the first place.
- `references/layer-structure.md`: layer rules and import directions.
