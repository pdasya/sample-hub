import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";
import { Link } from "react-router";

import { apiRequest, type Schema } from "@shared/api";
import { PATHS } from "@shared/config";
import type { ReturnState } from "@shared/lib/return-state";
import { Button } from "@shared/ui/button";
import { ClosedForm } from "@shared/ui/closed-form";
import { FailureAlert } from "@shared/ui/failure-alert";
import { Field } from "@shared/ui/field";

import { EXTERNAL_STEP_STRINGS } from "../config/strings";
import { isEnded, linkingFailed } from "../model/failure-texts";

const { link: STRINGS, failed: FAILED } = EXTERNAL_STEP_STRINGS;

/** Signs in to the account that already has the address, and links the other service to it. */
export const LinkForm = ({
  email,
  providerName,
  returning,
  onLinked,
  onLeave,
}: {
  email: string;
  providerName: string;
  returning: ReturnState;
  onLinked: (step: Schema<"SignedInStep">) => Promise<void>;
  onLeave: () => void;
}) => {
  const password = useRef<HTMLInputElement>(null);
  const [isMissing, setIsMissing] = useState(false);

  useEffect(() => {
    password.current?.focus();
  }, []);

  const link = useMutation({
    mutationFn: async (typed: string) => {
      await onLinked(
        await apiRequest("post", "/api/external-sign-in/link", {
          body: { email, password: typed },
        }),
      );
    },
    onError: () => {
      password.current?.focus();
      password.current?.select();
    },
  });

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (link.isPending) {
      return;
    }

    // Read from the field, because a password manager can fill it without an event for React.
    const typed = password.current?.value ?? "";
    setIsMissing(typed === "");

    if (typed === "") {
      link.reset();
      password.current?.focus();
    } else {
      link.mutate(typed);
    }
  };

  if (link.error !== null && isEnded(link.error)) {
    return <ClosedForm texts={FAILED.ended} onAction={onLeave} />;
  }

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {STRINGS.explanation(providerName)}
      </p>
      {link.isError && <FailureAlert texts={linkingFailed(link.error)} />}
      <form
        method="post"
        noValidate
        onSubmit={submit}
        className="flex flex-col gap-3"
      >
        <Field
          label={STRINGS.email}
          error={undefined}
          type="email"
          name="email"
          autoComplete="username"
          readOnly
          value={email}
        />
        <Field
          ref={password}
          label={STRINGS.password}
          labelAction={
            <Link
              to={PATHS.resetPassword}
              state={{ ...returning, email }}
              className="text-foreground underline"
            >
              {STRINGS.forgotPassword}
            </Link>
          }
          error={isMissing ? STRINGS.passwordMissing : undefined}
          type="password"
          isSending={link.isPending}
          name="password"
          autoComplete="current-password"
        />
        <Button
          type="submit"
          size="lg"
          aria-disabled={link.isPending}
          className="aria-disabled:opacity-50"
        >
          {link.isPending ? STRINGS.submitting : STRINGS.submit(providerName)}
        </Button>
        <Button type="button" size="lg" variant="outline" onClick={onLeave}>
          {STRINGS.otherWay}
        </Button>
      </form>
    </>
  );
};
