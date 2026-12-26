import { EyeIcon, EyeOffIcon } from "lucide-react";
import { type ComponentProps, useState } from "react";

import { SHARED_STRINGS } from "../config";
import { cn } from "../lib/utils";
import { Input } from "./input";

/** A password with a button that shows it. */
export const PasswordInput = ({
  className,
  isSending,
  ...input
}: {
  /** Hides the password. A form that only found a mistake leaves it as it was. */
  isSending: boolean;
} & Omit<ComponentProps<typeof Input>, "type">) => {
  const [isShown, setIsShown] = useState(false);

  // The state changes too, so that the password stays hidden if the form comes back with an error.
  if (isSending && isShown) {
    setIsShown(false);
  }

  const Icon = isShown ? EyeOffIcon : EyeIcon;
  const action = isShown
    ? SHARED_STRINGS.hidePassword
    : SHARED_STRINGS.showPassword;

  return (
    <div className="relative">
      <Input
        {...input}
        type={isShown ? "text" : "password"}
        // As text, a phone would change the first letter, and a browser may send the text to a
        // spelling service.
        autoCapitalize="none"
        autoCorrect="off"
        spellCheck={false}
        // Edge has a button of its own.
        className={cn("pr-11 [&::-ms-reveal]:hidden", className)}
      />
      <button
        type="button"
        aria-label={action}
        title={action}
        className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-md text-(--color-zinc-600) outline-hidden hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring"
        onMouseDown={(event) => {
          // The cursor stays in the field.
          event.preventDefault();
        }}
        onClick={() => {
          setIsShown(!isShown);
        }}
      >
        <Icon aria-hidden="true" className="size-4" />
      </button>
    </div>
  );
};
