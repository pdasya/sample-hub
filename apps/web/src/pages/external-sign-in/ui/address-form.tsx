import { useMutation } from "@tanstack/react-query";
import { type SubmitEvent, useEffect, useRef, useState } from "react";

import { apiRequest, type Schema } from "@shared/api";
import {
  findPersonProblems,
  type PersonProblems,
  readPersonProblems,
} from "@shared/lib/person-problems";
import { Button } from "@shared/ui/button";
import { ClosedForm } from "@shared/ui/closed-form";
import { FailureAlert } from "@shared/ui/failure-alert";
import { PersonFields } from "@shared/ui/person-fields";

import { EXTERNAL_STEP_STRINGS } from "../config/strings";
import { confirmingFailed, isEnded } from "../model/failure-texts";
import type { EnteredAddress } from "../model/pending-step";

const { address: STRINGS, failed: FAILED } = EXTERNAL_STEP_STRINGS;

const hasProblems = (problems: PersonProblems) =>
  Object.keys(problems).length > 0;

/** Asks for the address that the other service does not send, and for the name if it is hidden. */
export const AddressForm = ({
  initialValues,
  entered,
  providerName,
  onCodeSent,
  onLeave,
}: {
  initialValues: EnteredAddress;
  /** What a code was already sent for. */
  entered: EnteredAddress | undefined;
  providerName: string;
  onCodeSent: (step: Schema<"EnterCodeStep">, entered: EnteredAddress) => void;
  onLeave: () => void;
}) => {
  const name = useRef<HTMLInputElement>(null);
  const email = useRef<HTMLInputElement>(null);
  const [problems, setProblems] = useState<PersonProblems>({});

  useEffect(() => {
    const first = name.current?.value === "" ? name : email;
    first.current?.focus();
  }, []);

  const show = (found: PersonProblems) => {
    setProblems(found);

    if (found.name !== undefined) {
      name.current?.focus();
    } else if (found.email !== undefined) {
      email.current?.focus();
    }
  };

  const send = useMutation({
    mutationFn: (body: EnteredAddress) =>
      apiRequest("post", "/api/external-sign-in/address", { body }),
    onError: (error) => {
      show(readPersonProblems(error));
    },
  });

  const submit = (event: SubmitEvent<HTMLFormElement>) => {
    event.preventDefault();

    if (send.isPending) {
      return;
    }

    // Read from the fields, because a browser can fill them without an event for React.
    const values = {
      name: name.current?.value.trim() ?? "",
      email: email.current?.value.trim() ?? "",
    };
    const found = findPersonProblems(values);
    show(found);

    if (hasProblems(found)) {
      send.reset();
    } else if (
      values.name === entered?.name &&
      values.email === entered.email
    ) {
      // Another email would make the code in the first one worthless.
      onCodeSent({ step: "enter_code", email: values.email }, values);
    } else {
      send.mutate(values, {
        // Not in `useMutation`: there it would also run after the person has left this page.
        onSuccess: (step) => {
          onCodeSent(step, values);
        },
      });
    }
  };

  if (send.error !== null && isEnded(send.error)) {
    return <ClosedForm texts={FAILED.ended} onAction={onLeave} />;
  }

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {STRINGS.explanation(providerName)}
      </p>
      {send.isError && !hasProblems(readPersonProblems(send.error)) && (
        <FailureAlert texts={confirmingFailed(send.error)} />
      )}
      <form
        method="post"
        noValidate
        onSubmit={submit}
        className="flex flex-col gap-3"
      >
        <PersonFields
          nameRef={name}
          emailRef={email}
          problems={problems}
          defaultValues={initialValues}
        />
        <Button
          type="submit"
          size="lg"
          aria-disabled={send.isPending}
          className="aria-disabled:opacity-50"
        >
          {send.isPending ? STRINGS.submitting : STRINGS.submit}
        </Button>
        <Button type="button" size="lg" variant="outline" onClick={onLeave}>
          {EXTERNAL_STEP_STRINGS.link.otherWay}
        </Button>
      </form>
    </>
  );
};
