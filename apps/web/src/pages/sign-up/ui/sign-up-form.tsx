import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { apiRequest, type Schema } from "@shared/api";
import { SHARED_STRINGS } from "@shared/config";
import {
  findConfirmationProblemWhileTyping,
  passwordLength,
} from "@shared/lib/new-password";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { Field } from "@shared/ui/field";
import { NewPasswordFields } from "@shared/ui/new-password-fields";

import { SIGN_UP_STRINGS } from "../config/strings";
import { failureTexts } from "../model/failure-texts";
import {
  findProblems,
  NameProblem,
  readProblems,
  type SignUpProblems,
} from "../model/sign-up-problems";

type SignUpValues = Schema<"SignUpRequest">;

const hasProblems = (problems: SignUpProblems) =>
  Object.keys(problems).length > 0;

const nameError = (problem: NameProblem | undefined) => {
  if (problem === undefined) {
    return undefined;
  }

  return problem === NameProblem.Missing
    ? SIGN_UP_STRINGS.nameMissing
    : SIGN_UP_STRINGS.nameInvalid;
};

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
  const confirmation = useRef<HTMLInputElement>(null);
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
    } else if (found.confirmation !== undefined) {
      confirmation.current?.focus();
    }
  };

  const compare = () => {
    const found = findConfirmationProblemWhileTyping(
      password.current?.value ?? "",
      confirmation.current?.value ?? "",
    );
    setProblems((shown) => ({ ...shown, confirmation: found }));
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
    const found = findProblems(values, confirmation.current?.value ?? "");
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
      <NewPasswordFields
        passwordRef={password}
        confirmationRef={confirmation}
        label={SIGN_UP_STRINGS.password}
        problem={problems.password}
        confirmationProblem={problems.confirmation}
        length={length}
        onLengthChange={(changed) => {
          setLength(changed);
          setProblems((shown) => ({ ...shown, password: undefined }));
        }}
        onChange={compare}
        isSending={signUp.isPending}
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
