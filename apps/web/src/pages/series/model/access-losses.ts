import type { Schema } from "@shared/api";

type Member = Schema<"SeriesMemberSummary">;

/** What the members of the space may do in a series that is opened less than before. */
export type NarrowerAccess = Exclude<Schema<"GroupAccess">, "edit">;

/**
 * Who can do less once the space has this access. The role given in the series stays, and the one
 * through the space ends or becomes Viewer.
 */
export const findLosses = (
  members: readonly Member[],
  groupAccess: NarrowerAccess,
) => {
  const throughGroup = groupAccess === "none" ? null : "viewer";
  const roleAfter = ({ direct_role: directRole }: Member) =>
    directRole ?? throughGroup;

  return {
    loseAccess: members.filter(
      (member) => member.role !== null && roleAfter(member) === null,
    ),
    onlyView: members.filter(
      (member) => member.role === "editor" && roleAfter(member) === "viewer",
    ),
  };
};
