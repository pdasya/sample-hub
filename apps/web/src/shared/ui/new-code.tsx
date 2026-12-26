import { SHARED_STRINGS } from "../config";
import { Button } from "./button";

const STRINGS = SHARED_STRINGS.emailCode;

/** Stands in the form with the code, and says when a new one was sent. */
export const NewCodeButton = ({
  isBusy,
  isSending,
  isSent,
  onSend,
}: {
  isBusy: boolean;
  isSending: boolean;
  isSent: boolean;
  onSend: () => void;
}) => (
  <>
    <Button
      type="button"
      variant="outline"
      size="lg"
      aria-disabled={isBusy}
      className="aria-disabled:opacity-50"
      onClick={onSend}
    >
      {isSending ? STRINGS.sendingNew : STRINGS.sendNew}
    </Button>
    <div
      role="status"
      className="text-[13px] text-success-foreground empty:-mt-3"
    >
      {isSent && STRINGS.newSent}
    </div>
  </>
);

export const NoEmailHelp = ({
  onChangeEmail,
}: {
  onChangeEmail: () => void;
}) => (
  <p className="m-0 text-[13px] text-(--color-zinc-600)">
    {STRINGS.noEmail}{" "}
    <button
      type="button"
      className="font-medium text-foreground underline"
      onClick={onChangeEmail}
    >
      {STRINGS.changeEmail}
    </button>
    .
  </p>
);
