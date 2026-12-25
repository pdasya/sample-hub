import { useMutation, useQueryClient } from "@tanstack/react-query";
import { CircleAlertIcon } from "lucide-react";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import {
  ApiError,
  ApiErrorCode,
  apiRequest,
  type Schema,
  startSession,
} from "@/shared/api";
import { Alert, AlertDescription, AlertTitle } from "@/shared/ui/alert";
import { Button } from "@/shared/ui/button";

import { SIGN_IN_STRINGS } from "../config/strings";
import { Field } from "./field";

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
      return FAILED.lostConnection;
    default:
      return FAILED.other;
  }
};

const FailureAlert = ({ error }: { error: Error }) => {
  const { title, explanation } = failureTexts(error);

  return (
    <Alert role="alert" variant="destructive">
      <CircleAlertIcon aria-hidden="true" />
      <AlertTitle>{title}</AlertTitle>
      <AlertDescription>
        <p className="m-0">{explanation}</p>
      </AlertDescription>
    </Alert>
  );
};

export const SignInForm = () => {
  const queryClient = useQueryClient();
  const email = useRef<HTMLInputElement>(null);
  const password = useRef<HTMLInputElement>(null);
  const [invalid, setInvalid] = useState({ email: false, password: false });

  // Otherwise the focus would be lost with the screen that led here.
  useEffect(() => {
    email.current?.focus();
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

    if (nowInvalid.email) {
      email.current?.focus();
    } else if (nowInvalid.password) {
      password.current?.focus();
    } else {
      signIn.mutate(credentials);
    }
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-3"
    >
      {signIn.isError && <FailureAlert error={signIn.error} />}
      <Field
        ref={email}
        label={SIGN_IN_STRINGS.email}
        error={invalid.email ? SIGN_IN_STRINGS.emailInvalid : undefined}
        type="email"
        name="email"
        autoComplete="username"
        placeholder={SIGN_IN_STRINGS.emailPlaceholder}
      />
      <Field
        ref={password}
        label={SIGN_IN_STRINGS.password}
        error={invalid.password ? SIGN_IN_STRINGS.passwordMissing : undefined}
        type="password"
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
