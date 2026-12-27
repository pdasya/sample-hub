import { type ReactNode, useId } from "react";

import { cn } from "@shared/lib/utils";
import { FieldError } from "@shared/ui/field";
import {
  Select,
  SelectContent,
  SelectItem,
  SelectTrigger,
  SelectValue,
} from "@shared/ui/select";

/** A list to choose from, with its label and, if nothing fitting was chosen, what to correct. */
export const ChoiceField = ({
  label,
  labelClassName,
  placeholder,
  value,
  choices,
  error,
  isDisabled = false,
  onChange,
}: {
  label: string;
  /** For a label that a heading above the column repeats. */
  labelClassName?: string;
  placeholder?: string;
  /** Empty until something is chosen. */
  value: string;
  choices: readonly { value: string; text: ReactNode }[];
  error: string | undefined;
  isDisabled?: boolean;
  onChange: (value: string) => void;
}) => {
  const labelId = useId();
  const id = useId();
  const errorId = useId();

  return (
    <div className="flex min-w-0 flex-col gap-1.5">
      <label
        id={labelId}
        htmlFor={id}
        className={cn("text-[13px] font-medium", labelClassName)}
      >
        {label}
      </label>
      <Select value={value} onValueChange={onChange} disabled={isDisabled}>
        <SelectTrigger
          id={id}
          // The label alone would hide the chosen value from a screen reader.
          aria-labelledby={`${labelId} ${id}`}
          aria-invalid={error !== undefined}
          aria-describedby={error === undefined ? undefined : errorId}
          className="w-full bg-background data-[size=default]:h-10"
        >
          <SelectValue placeholder={placeholder} />
        </SelectTrigger>
        <SelectContent
          position="popper"
          onKeyDown={(event) => {
            // The same key press would also click a button that gets the focus from the choice.
            if (event.key === "Enter") {
              event.preventDefault();
            }
          }}
        >
          {choices.map((choice) => (
            <SelectItem key={choice.value} value={choice.value}>
              {choice.text}
            </SelectItem>
          ))}
        </SelectContent>
      </Select>
      {error !== undefined && <FieldError id={errorId}>{error}</FieldError>}
    </div>
  );
};
