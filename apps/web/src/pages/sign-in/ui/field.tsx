import { type ComponentProps, useId } from "react";

import { Input } from "@/shared/ui/input";

/** An input with its label and, if it was filled in wrongly, what to correct. */
export const Field = ({
  label,
  error,
  ...input
}: { label: string; error: string | undefined } & ComponentProps<
  typeof Input
>) => {
  const id = useId();
  const errorId = useId();

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium">
        {label}
      </label>
      <Input
        id={id}
        className="h-10 bg-background"
        aria-invalid={error !== undefined}
        aria-describedby={error === undefined ? undefined : errorId}
        {...input}
      />
      {error !== undefined && (
        <p id={errorId} className="m-0 text-xs text-destructive">
          {error}
        </p>
      )}
    </div>
  );
};
