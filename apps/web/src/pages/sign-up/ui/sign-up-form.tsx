import { useMutation } from "@tanstack/react-query";
import { CheckIcon } from "lucide-react";
import { type Ref, type SubmitEvent, useEffect, useRef, useState } from "react";

import { apiRequest, type Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { Field } from "@shared/ui/field";

import { SIGN_UP_STRINGS } from "../config/strings";
import { failureTexts } from "../model/failure-texts";
import {
  findProblems,
  isLongEnough,
  passwordLength,
  Problem,
  readProblems,
  type SignUpProblems,
} from "../model/sign-up-problems";

type SignUpValues = Schema<"SignUpRequest">;

const hasProblems = (problems: SignUpProblems) =>
  Object.keys(problems).length > 0;

const nameError = (problem: Problem | undefined) => {
  if (problem === undefined) {
    return undefined;
  }

  return problem === Problem.Missing
    ? SIGN_UP_STRINGS.nameMissing
    : SIGN_UP_STRINGS.nameInvalid;
};

/** The text about the length follows the typing and goes away when the password is long enough. */
const passwordError = (problem: Problem | undefined, length: number) => {
  switch (problem) {
    case undefined:
      return undefined;
    case Problem.TooShort:
      return isLongEnough(length)
        ? undefined
        : SIGN_UP_STRINGS.passwordTooShort(length);
    case Problem.TooEasy:
      return SIGN_UP_STRINGS.passwordTooEasy;
    default:
      return SIGN_UP_STRINGS.passwordInvalid;
  }
};

/** Leaves out the rule about the length while the error says the same. */
const PasswordRules = ({
  length,
  isTooShortShown,
}: {
  length: number;
  isTooShortShown: boolean;
}) => (
  <>
    {isLongEnough(length) && (
      <p className="m-0 flex items-center gap-1 text-success-foreground">
        <CheckIcon aria-hidden="true" className="size-3 flex-none" />
        {SIGN_UP_STRINGS.passwordLongEnough}
      </p>
    )}
    {!isLongEnough(length) && !isTooShortShown && (
      <p className="m-0">{SIGN_UP_STRINGS.passwordLength}</p>
    )}
    <p className="m-0">{SIGN_UP_STRINGS.passwordPredictable}</p>
  </>
);

const PasswordField = ({
  ref,
  problem,
  length,
  onLengthChange,
  defaultValue,
}: {
  ref: Ref<HTMLInputElement>;
  problem: Problem | undefined;
  length: number;
  onLengthChange: (length: number) => void;
  defaultValue: string;
}) => (
  <Field
    ref={ref}
    label={SIGN_UP_STRINGS.password}
    hint={
      <PasswordRules
        length={length}
        isTooShortShown={problem === Problem.TooShort}
      />
    }
    error={passwordError(problem, length)}
    type="password"
    name="password"
    autoComplete="new-password"
    defaultValue={defaultValue}
    onChange={(event) => {
      onLengthChange(passwordLength(event.target.value));
    }}
  />
);

export const SignUpForm = ({
  initialValues,
  onCodeSent,
}: {
  initialValues: SignUpValues;
  onCodeSent: (id: string, values: SignUpValues) => void;
}) => {
  const name = useRef<HTMLInputElement>(null);
  const email = useRef<HTMLInputElement>(null);
  const password = useRef<HTMLInputElement>(null);
  const [length, setLength] = useState(passwordLength(initialValues.password));
  const [problems, setProblems] = useState<SignUpProblems>({});

  // Otherwise the focus would be lost with the screen that led here.
  useEffect(() => {
    name.current?.focus();
  }, []);

  const show = (found: SignUpProblems) => {
    setProblems(found);

    if (found.name !== undefined) {
      name.current?.focus();
    } else if (found.email !== undefined) {
      email.current?.focus();
    } else if (found.password !== undefined) {
      password.current?.focus();
    }
  };

  const signUp = useMutation({
    mutationFn: (body: SignUpValues) =>
      apiRequest("post", "/api/sign-ups", { body }),
    onError: (error) => {
      show(readProblems(error));
    },
  });

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (signUp.isPending) {
      return;
    }

    // Read from the fields, because a password manager can fill them without an event for React.
    const values = {
      name: name.current?.value.trim() ?? "",
      email: email.current?.value.trim() ?? "",
      password: password.current?.value ?? "",
    };
    const found = findProblems(values);
    setLength(passwordLength(values.password));
    show(found);

    if (hasProblems(found)) {
      signUp.reset();
    } else {
      signUp.mutate(values, {
        // Not in `useMutation`: there it would also run after the person has left this page.
        onSuccess: ({ id }) => {
          onCodeSent(id, values);
        },
      });
    }
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-3"
    >
      {signUp.isError && !hasProblems(readProblems(signUp.error)) && (
        <FailureAlert texts={failureTexts(signUp.error)} />
      )}
      <Field
        ref={name}
        label={SIGN_UP_STRINGS.name}
        error={nameError(problems.name)}
        type="text"
        name="name"
        autoComplete="name"
        placeholder={SIGN_UP_STRINGS.namePlaceholder}
        defaultValue={initialValues.name}
      />
      <Field
        ref={email}
        label={SIGN_UP_STRINGS.email}
        error={
          problems.email === undefined ? undefined : SHARED_STRINGS.emailInvalid
        }
        type="email"
        name="email"
        autoComplete="username"
        placeholder={SHARED_STRINGS.emailPlaceholder}
        defaultValue={initialValues.email}
      />
      <PasswordField
        ref={password}
        problem={problems.password}
        length={length}
        onLengthChange={setLength}
        defaultValue={initialValues.password}
      />
      <Button
        type="submit"
        size="lg"
        aria-disabled={signUp.isPending}
        className="aria-disabled:opacity-50"
      >
        {signUp.isPending ? SIGN_UP_STRINGS.submitting : SIGN_UP_STRINGS.submit}
      </Button>
    </form>
  );
};
