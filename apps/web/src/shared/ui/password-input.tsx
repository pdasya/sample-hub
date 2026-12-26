import { EyeIcon, EyeOffIcon } from "lucide-react";
import { type ComponentProps, useEffect, useRef, useState } from "react";

import { SHARED_STRINGS } from "../config";
import { cn } from "../lib/utils";
import { Input } from "./input";

/** A password with a button that shows it. */
export const PasswordInput = ({
  className,
  ...input
}: Omit<ComponentProps<typeof Input>, "type">) => {
  const box = useRef<HTMLDivElement>(null);
  const [isShown, setIsShown] = useState(false);

  // While the form is being sent, nobody checks the password any more.
  useEffect(() => {
    const form = box.current?.closest("form");
    const hide = () => {
      setIsShown(false);
    };
    form?.addEventListener("submit", hide);

    return () => {
      form?.removeEventListener("submit", hide);
    };
  }, []);

  const Icon = isShown ? EyeOffIcon : EyeIcon;
  const action = isShown
    ? SHARED_STRINGS.hidePassword
    : SHARED_STRINGS.showPassword;

  return (
    <div ref={box} className="relative">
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
        className="absolute inset-y-0 right-0 flex w-10 items-center justify-center rounded-md text-(--color-zinc-600) outline-none hover:text-foreground focus-visible:ring-[3px] focus-visible:ring-ring"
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
