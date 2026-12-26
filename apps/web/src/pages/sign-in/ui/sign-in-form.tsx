import { useMutation, useQueryClient } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import {
  ApiError,
  ApiErrorCode,
  apiRequest,
  type Schema,
  startSession,
} from "@shared/api";
import { PATHS, SHARED_STRINGS } from "@shared/config";
import type { ReturnState } from "@shared/lib/return-state";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { Field } from "@shared/ui/field";

import { SIGN_IN_STRINGS } from "../config/strings";

const FAILED = SIGN_IN_STRINGS.failed;

/** The rules of the API: visible ASCII characters around one `@`, at most 254 of them. */
const EMAIL_PATTERN = /^(?=.{3,254}$)[!-?A-~]+@[!-?A-~]+$/;

const failureTexts = (error: Error) => {
  switch (error instanceof ApiError ? error.code : undefined) {
    case ApiErrorCode.WrongCredentials:
      return FAILED.wrongCredentials;
    case ApiErrorCode.TooManyAttempts:
      return FAILED.tooManyAttempts;
    case ApiErrorCode.NetworkError:
      return SHARED_STRINGS.states.lostConnection;
    default:
      return FAILED.other;
  }
};

export const SignInForm = ({ returning }: { returning: ReturnState }) => {
  const queryClient = useQueryClient();
  const email = useRef<HTMLInputElement>(null);
  const password = useRef<HTMLInputElement>(null);
  const [invalid, setInvalid] = useState({ email: false, password: false });

  // Otherwise the focus would be lost with the screen that led here.
  useEffect(() => {
    (email.current?.value === "" ? email : password).current?.focus();
  }, []);

  const signIn = useMutation({
    mutationFn: (body: Schema<"Credentials">) =>
      apiRequest("post", "/api/session", { body }),
    onSuccess: (account) => startSession(queryClient, account),
    onError: (error) => {
      if (
        error instanceof ApiError &&
        error.code === ApiErrorCode.WrongCredentials
      ) {
        password.current?.focus();
        password.current?.select();
      }
    },
  });

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (signIn.isPending) {
      return;
    }

    // Read from the fields, because a password manager can fill them without an event for React.
    const credentials = {
      email: email.current?.value.trim() ?? "",
      password: password.current?.value ?? "",
    };
    const nowInvalid = {
      email: !EMAIL_PATTERN.test(credentials.email),
      password: credentials.password === "",
    };
    setInvalid(nowInvalid);

    if (!nowInvalid.email && !nowInvalid.password) {
      signIn.mutate(credentials);

      return;
    }
    signIn.reset();
    (nowInvalid.email ? email : password).current?.focus();
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-3"
    >
      {signIn.isError && <FailureAlert texts={failureTexts(signIn.error)} />}
      <Field
        ref={email}
        label={SIGN_IN_STRINGS.email}
        error={invalid.email ? SHARED_STRINGS.emailInvalid : undefined}
        type="email"
        name="email"
        autoComplete="username"
        placeholder={SHARED_STRINGS.emailPlaceholder}
        defaultValue={returning.email}
      />
      <Field
        ref={password}
        label={SIGN_IN_STRINGS.password}
        labelAction={
          <Link
            to={PATHS.resetPassword}
            state={returning}
            className="text-foreground underline"
          >
            {SIGN_IN_STRINGS.forgotPassword}
          </Link>
        }
        error={invalid.password ? SIGN_IN_STRINGS.passwordMissing : undefined}
        type="password"
        isSending={signIn.isPending}
        name="password"
        autoComplete="current-password"
      />
      <Button
        type="submit"
        size="lg"
        aria-disabled={signIn.isPending}
        className="aria-disabled:opacity-50"
      >
        {signIn.isPending ? SIGN_IN_STRINGS.submitting : SIGN_IN_STRINGS.submit}
      </Button>
    </form>
  );
};
