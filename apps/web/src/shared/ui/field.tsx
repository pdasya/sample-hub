import { type ComponentProps, type ReactNode, useId } from "react";

import { Input } from "./input";
import { PasswordInput } from "./password-input";

/** Under a field: what to correct. Refer to its id in `aria-describedby`. */
export const FieldError = ({
  id,
  children,
}: {
  id: string;
  children: ReactNode;
}) => (
  <p id={id} className="m-0 text-xs text-destructive">
    {children}
  </p>
);

/** An input with its label, the rules for it and, if it was filled in wrongly, what to correct. */
export const Field = ({
  label,
  labelAction,
  hint,
  error,
  type,
  isSending = false,
  ...input
}: {
  label: string;
  /** On the line of the label, such as a link for a forgotten password. */
  labelAction?: ReactNode;
  hint?: ReactNode;
  error: string | undefined;
  /** Hides a password that is shown while the form is being sent. */
  isSending?: boolean;
} & ComponentProps<typeof Input>) => {
  const id = useId();
  const hintId = useId();
  const errorId = useId();
  const descriptionIds = [
    error !== undefined && errorId,
    hint !== undefined && hintId,
  ].filter((descriptionId) => descriptionId !== false);

  const inputProps = {
    id,
    className: "h-10 bg-background",
    "aria-invalid": error !== undefined,
    "aria-describedby": descriptionIds.join(" ") || undefined,
    ...input,
  };

  return (
    <div className="flex flex-col gap-1.5">
      <div className="flex items-baseline justify-between gap-3 text-[13px]">
        <label htmlFor={id} className="font-medium">
          {label}
        </label>
        {labelAction}
      </div>
      {type === "password" ? (
        <PasswordInput isSending={isSending} {...inputProps} />
      ) : (
        <Input type={type} {...inputProps} />
      )}
      {error !== undefined && <FieldError id={errorId}>{error}</FieldError>}
      {hint !== undefined && (
        <div id={hintId} className="text-xs text-(--color-zinc-600)">
          {hint}
        </div>
      )}
    </div>
  );
};
