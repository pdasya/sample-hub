import { readDetails } from "../api";
import { looksLikeEmail } from "./email";

export enum NameProblem {
  Missing,
  Invalid,
}

/** What is wrong with the name and the address of a person. A field that is fine is left out. */
export interface PersonProblems {
  name?: NameProblem;
  email?: true;
}

/** What can be seen without the API, which checks everything again and more. */
export const findPersonProblems = ({
  name,
  email,
}: {
  name: string;
  email: string;
}): PersonProblems => ({
  ...(name === "" && { name: NameProblem.Missing }),
  ...(!looksLikeEmail(email) && { email: true }),
});

/** The fields that the API refused. Empty if the request failed for another reason. */
export const readPersonProblems = (error: Error | null): PersonProblems => {
  const refused = new Set(
    readDetails(error).map(({ location }) => location[1]),
  );

  return {
    ...(refused.has("name") && { name: NameProblem.Invalid }),
    ...(refused.has("email") && { email: true }),
  };
};
