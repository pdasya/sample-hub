import type { Schema } from "@shared/api";
import {
  type ConfirmationProblem,
  findConfirmationProblem,
  findPasswordProblem,
  type PasswordProblem,
  readPasswordProblem,
} from "@shared/lib/new-password";
import {
  findPersonProblems,
  type PersonProblems,
  readPersonProblems,
} from "@shared/lib/person-problems";

/** What is wrong with each field. A field that is fine is left out. */
export interface SignUpProblems extends PersonProblems {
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
    ...findPersonProblems({ name, email }),
    ...(passwordProblem !== undefined && { password: passwordProblem }),
    ...(confirmationProblem !== undefined && {
      confirmation: confirmationProblem,
    }),
  };
};

/** The fields that the API refused. Empty if the request failed for another reason. */
export const readProblems = (error: Error): SignUpProblems => {
  const passwordProblem = readPasswordProblem(error);

  return {
    ...readPersonProblems(error),
    ...(passwordProblem !== undefined && { password: passwordProblem }),
  };
};
