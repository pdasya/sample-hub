import { expect, test } from "vitest";

import type { Schema } from "@shared/api";

import { findLosses } from "./access-losses";

type Role = Schema<"Role"> | null;

const member = (
  name: string,
  role: Role,
  directRole: Role,
  groupRole: Role,
): Schema<"SeriesMemberSummary"> => ({
  account_id: name,
  name,
  email: `${name}@example.com`,
  role,
  direct_role: directRole,
  group_role: groupRole,
});

// Invented people in a series that the whole space can edit.
const MEMBERS = [
  member("owner", "owner", "owner", "editor"),
  member("direct-editor", "editor", "editor", "viewer"),
  member("direct-viewer", "editor", "viewer", "editor"),
  member("group-editor", "editor", null, "editor"),
  member("group-viewer", "viewer", null, "viewer"),
];

const namesOf = (members: readonly Schema<"SeriesMemberSummary">[]) =>
  members.map(({ name }) => name);

test("closing takes the access of everyone without a role in the series", () => {
  const { loseAccess, onlyView } = findLosses(MEMBERS, "none");

  expect(namesOf(loseAccess)).toEqual(["group-editor", "group-viewer"]);
  expect(namesOf(onlyView)).toEqual(["direct-viewer"]);
});

test("only viewing takes nobody's access, but the right to change", () => {
  const { loseAccess, onlyView } = findLosses(MEMBERS, "view");

  expect(namesOf(loseAccess)).toEqual([]);
  expect(namesOf(onlyView)).toEqual(["direct-viewer", "group-editor"]);
});

test("nobody loses what they do not have", () => {
  const closed = [
    member("owner", "owner", "owner", null),
    member("outside", null, null, null),
  ];

  expect(findLosses(closed, "none")).toEqual({ loseAccess: [], onlyView: [] });
});
