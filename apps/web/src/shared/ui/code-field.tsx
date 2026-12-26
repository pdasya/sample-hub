import { type Ref, useId } from "react";

import { SHARED_STRINGS } from "../config";
import { CodeInput } from "./code-input";
import { FieldError } from "./field";

/** The code from an email, with its label and what is wrong with it. */
export const CodeField = ({
  ref,
  value,
  problem,
  onChange,
}: {
  ref: Ref<HTMLInputElement>;
  value: string;
  problem: string | undefined;
  onChange: (value: string) => void;
}) => {
  const id = useId();
  const errorId = useId();

  return (
    <div className="flex flex-col gap-1.5">
      <label htmlFor={id} className="text-[13px] font-medium">
        {SHARED_STRINGS.emailCode.label}
      </label>
      <CodeInput
        ref={ref}
        id={id}
        value={value}
        onChange={onChange}
        errorId={problem === undefined ? undefined : errorId}
      />
      <div role="alert" className="empty:-mt-1.5">
        {problem !== undefined && (
          <FieldError id={errorId}>{problem}</FieldError>
        )}
      </div>
    </div>
  );
};
