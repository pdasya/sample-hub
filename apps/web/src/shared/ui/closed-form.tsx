import { useEffect, useRef } from "react";

import { Button } from "./button";
import { FailureAlert } from "./failure-alert";

/** Instead of a form that cannot succeed any more: why, and the one thing that helps. */
export const ClosedForm = ({
  texts,
  onAction,
}: {
  texts: { title: string; explanation: string; action: string };
  onAction: () => void;
}) => {
  const button = useRef<HTMLButtonElement>(null);

  // The button that had the focus is gone.
  useEffect(() => {
    button.current?.focus();
  }, []);

  return (
    <>
      <FailureAlert texts={texts} />
      <Button ref={button} type="button" size="lg" onClick={onAction}>
        {texts.action}
      </Button>
    </>
  );
};
