import { readDetails, type Schema } from "@shared/api";
import { looksLikeEmail } from "@shared/lib/email";
import {
  type ConfirmationProblem,
  findConfirmationProblem,
  findPasswordProblem,
  type PasswordProblem,
  readPasswordProblem,
} from "@shared/lib/new-password";

export enum NameProblem {
  Missing,
  Invalid,
}

/** What is wrong with each field. A field that is fine is left out. */
export interface SignUpProblems {
  name?: NameProblem;
  email?: true;
  password?: PasswordProblem | undefined;
  confirmation?: ConfirmationProblem | undefined;
}

/** What can be seen without the API, which checks everything again and more. */
export const findProblems = (
  { name, email, password }: Schema<"SignUpRequest">,
  confirmation: string,
): SignUpProblems => {
  const passwordProblem = findPasswordProblem(password);
  const confirmationProblem = findConfirmationProblem(password, confirmation);

  return {
    ...(name === "" && { name: NameProblem.Missing }),
    ...(!looksLikeEmail(email) && { email: true }),
    ...(passwordProblem !== undefined && { password: passwordProblem }),
    ...(confirmationProblem !== undefined && {
      confirmation: confirmationProblem,
    }),
  };
};

/** The fields that the API refused. Empty if the request failed for another reason. */
export const readProblems = (error: Error): SignUpProblems => {
  const refused = new Set(
    readDetails(error).map(({ location }) => location[1]),
  );
  const passwordProblem = readPasswordProblem(error);

  return {
    ...(refused.has("name") && { name: NameProblem.Invalid }),
    ...(refused.has("email") && { email: true }),
    ...(passwordProblem !== undefined && { password: passwordProblem }),
  };
};
