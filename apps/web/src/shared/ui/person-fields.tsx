import type { Ref } from "react";

import { SHARED_STRINGS } from "../config";
import { NameProblem, type PersonProblems } from "../lib/person-problems";
import { Field } from "./field";

const STRINGS = SHARED_STRINGS.person;

const nameError = (problem: NameProblem | undefined) => {
  if (problem === undefined) {
    return undefined;
  }

  return problem === NameProblem.Missing
    ? STRINGS.nameMissing
    : STRINGS.nameInvalid;
};

/** The name and the address of someone who gets an account. */
export const PersonFields = ({
  nameRef,
  emailRef,
  problems,
  defaultValues,
}: {
  nameRef: Ref<HTMLInputElement>;
  emailRef: Ref<HTMLInputElement>;
  problems: PersonProblems;
  defaultValues: { name: string; email: string };
}) => (
  <>
    <Field
      ref={nameRef}
      label={STRINGS.name}
      error={nameError(problems.name)}
      type="text"
      name="name"
      autoComplete="name"
      placeholder={STRINGS.namePlaceholder}
      defaultValue={defaultValues.name}
    />
    <Field
      ref={emailRef}
      label={STRINGS.email}
      error={
        problems.email === undefined ? undefined : SHARED_STRINGS.emailInvalid
      }
      type="email"
      name="email"
      autoComplete="username"
      placeholder={SHARED_STRINGS.emailPlaceholder}
      defaultValue={defaultValues.email}
    />
  </>
);
