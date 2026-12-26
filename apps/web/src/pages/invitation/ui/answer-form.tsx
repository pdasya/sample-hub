import type { ComponentProps } from "react";

import type { Schema } from "@shared/api";
import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";

import { INVITATION_STRINGS } from "../config/strings";
import type { useAnswer } from "../model/answer";
import { failureTexts } from "../model/failure-texts";

export const AnswerForm = ({
  account,
  answer: { send, sending, error },
}: {
  account: Schema<"CurrentAccount">;
  answer: ReturnType<typeof useAnswer>;
}) => {
  const renderButton = (
    value: Schema<"Answer">,
    variant: ComponentProps<typeof Button>["variant"],
  ) => {
    const texts = INVITATION_STRINGS.answers[value];

    return (
      <Button
        size="lg"
        variant={variant}
        aria-disabled={sending !== undefined}
        className="aria-disabled:opacity-50"
        onClick={() => {
          send(value);
        }}
      >
        {sending === value ? texts.sending : texts.action}
      </Button>
    );
  };

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">
        {INVITATION_STRINGS.signedInAs}{" "}
        <bdi className="font-semibold break-words text-foreground">
          {account.name}
        </bdi>
        .
      </p>
      {error !== null && <FailureAlert texts={failureTexts(error)} />}
      <div className="flex flex-col gap-3">
        {renderButton("accept", "default")}
        {renderButton("decline", "outline")}
      </div>
    </>
  );
};
