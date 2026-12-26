import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { SHARED_STRINGS } from "@shared/config";
import { looksLikeEmail } from "@shared/lib/email";
import { readDetails } from "@shared/lib/new-password";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";
import { Field } from "@shared/ui/field";

import { PASSWORD_RESET_STRINGS } from "../config/strings";
import { sendingFailed } from "../model/failure-texts";
import type { PendingReset } from "../model/pending-reset";
import { useSendCode } from "../model/requests";

export const RequestForm = ({
  initialEmail,
  onCodeSent,
}: {
  initialEmail: string;
  onCodeSent: (reset: PendingReset) => void;
}) => {
  const input = useRef<HTMLInputElement>(null);
  const [isInvalid, setIsInvalid] = useState(false);
  const sendCode = useSendCode();
  const isRefused = readDetails(sendCode.error).length > 0;

  // Otherwise the focus would be lost with the screen that led here.
  useEffect(() => {
    input.current?.focus();
  }, []);

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (sendCode.isPending) {
      return;
    }

    // Read from the field, because a password manager can fill it without an event for React.
    const email = input.current?.value.trim() ?? "";
    setIsInvalid(!looksLikeEmail(email));

    if (looksLikeEmail(email)) {
      sendCode.mutate(email, {
        // Not in `useMutation`: there it would also run after the person has left this page.
        onSuccess: ({ id }) => {
          onCodeSent({ id, email });
        },
      });
    } else {
      sendCode.reset();
      input.current?.focus();
    }
  };

  return (
    <form
      method="post"
      noValidate
      onSubmit={submit}
      className="flex flex-col gap-3"
    >
      <p className="m-0 text-(--color-zinc-600)">
        {PASSWORD_RESET_STRINGS.explanation}
      </p>
      {sendCode.isError && !isRefused && (
        <FailureAlert texts={sendingFailed(sendCode.error)} />
      )}
      <Field
        ref={input}
        label={PASSWORD_RESET_STRINGS.email}
        error={isInvalid || isRefused ? SHARED_STRINGS.emailInvalid : undefined}
        type="email"
        name="email"
        autoComplete="username"
        placeholder={SHARED_STRINGS.emailPlaceholder}
        defaultValue={initialEmail}
      />
      <Button
        type="submit"
        size="lg"
        aria-disabled={sendCode.isPending}
        className="aria-disabled:opacity-50"
      >
        {sendCode.isPending
          ? PASSWORD_RESET_STRINGS.submitting
          : PASSWORD_RESET_STRINGS.submit}
      </Button>
    </form>
  );
};
