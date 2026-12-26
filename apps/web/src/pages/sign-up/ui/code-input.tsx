import {
  type ChangeEvent,
  type ClipboardEvent,
  type KeyboardEvent,
  type PointerEvent,
  type Ref,
  useEffect,
  useState,
} from "react";

import { cn } from "@shared/lib/utils";

import { CODE_LENGTH, readDigits, readTypedCode } from "../model/code-digits";

const BOXES = Array.from({ length: CODE_LENGTH }, (_, index) => index);

/** Selects the digit, so that typing replaces it. After the last digit there is only the cursor. */
const goTo = (input: HTMLInputElement, index: number) => {
  const start = Math.min(Math.max(index, 0), input.value.length);
  input.setSelectionRange(start, start + 1);
};

const boxAtCursor = ({ selectionStart }: HTMLInputElement) =>
  Math.min(selectionStart ?? 0, CODE_LENGTH - 1);

const Box = ({
  digit,
  isActive,
  isInvalid,
}: {
  digit: string | undefined;
  isActive: boolean;
  isInvalid: boolean;
}) => (
  <span
    className={cn(
      "flex h-13 items-center justify-center rounded-md border border-input bg-background font-mono text-[22px] shadow-xs",
      isInvalid && "border-destructive",
      isActive && "border-ring ring-[3px] ring-ring forced-colors:outline-2",
    )}
  >
    {digit}
    {isActive && digit === undefined && (
      <span className="h-6 w-px bg-foreground motion-safe:animate-caret-blink" />
    )}
  </span>
);

/**
 * Six boxes drawn under one transparent input. With one input, a screen reader announces one field,
 * and pasting and the code that a phone offers work by themselves.
 */
export const CodeInput = ({
  ref,
  id,
  value,
  onChange,
  errorId,
}: {
  ref: Ref<HTMLInputElement>;
  id: string;
  value: string;
  onChange: (value: string) => void;
  /** The id of the text that says what is wrong, if something is. */
  errorId: string | undefined;
}) => {
  const [activeBox, setActiveBox] = useState<number>();

  const showActiveBox = (input: HTMLInputElement) => {
    setActiveBox(boxAtCursor(input));
  };

  // Not `onSelect`: React misses changes of the selection that come from neither a key nor the
  // mouse, when the browser reports them on the input instead of on the document.
  useEffect(() => {
    const follow = () => {
      const focused = document.activeElement;

      if (focused instanceof HTMLInputElement && focused.id === id) {
        setActiveBox(boxAtCursor(focused));
      }
    };
    document.addEventListener("selectionchange", follow);

    return () => {
      document.removeEventListener("selectionchange", follow);
    };
  }, [id]);

  const change = ({ target }: ChangeEvent<HTMLInputElement>) => {
    const code = readTypedCode(target.value, value);
    const cursor = target.selectionStart ?? code.length;
    onChange(code);

    const isReplaced = code.length === value.length;

    // Correcting goes on digit by digit, and a full code has no room for one more.
    if (code === target.value && (isReplaced || code.length === CODE_LENGTH)) {
      goTo(target, cursor);
    }
    showActiveBox(target);
  };

  const paste = (event: ClipboardEvent<HTMLInputElement>) => {
    const code = readDigits(event.clipboardData.getData("text"));

    // The input inserts a part of a code by itself, where the cursor is.
    if (code.length === CODE_LENGTH) {
      event.preventDefault();
      onChange(code);
      setActiveBox(CODE_LENGTH - 1);
    }
  };

  const moveByKey = (event: KeyboardEvent<HTMLInputElement>) => {
    const input = event.currentTarget;
    const cursor = input.selectionStart ?? 0;
    const target = {
      ArrowLeft: cursor - 1,
      ArrowRight: cursor + 1,
      ArrowUp: 0,
      Home: 0,
      ArrowDown: CODE_LENGTH,
      End: CODE_LENGTH,
    }[event.key];

    if (
      target === undefined ||
      event.shiftKey ||
      event.metaKey ||
      event.altKey
    ) {
      return;
    }
    event.preventDefault();
    goTo(input, target);
    showActiveBox(input);
  };

  const moveByPointer = (event: PointerEvent<HTMLInputElement>) => {
    const input = event.currentTarget;
    const { left, width } = input.getBoundingClientRect();
    goTo(input, Math.floor(((event.clientX - left) / width) * CODE_LENGTH));
    showActiveBox(input);
  };

  // The focus can arrive before an emptied value is drawn.
  const shownBox =
    activeBox === undefined ? undefined : Math.min(activeBox, value.length);

  return (
    <div className="relative">
      <div aria-hidden="true" className="grid grid-cols-6 gap-2">
        {BOXES.map((index) => (
          <Box
            key={index}
            digit={value[index]}
            isActive={index === shownBox}
            isInvalid={errorId !== undefined}
          />
        ))}
      </div>
      <input
        ref={ref}
        id={id}
        type="text"
        name="code"
        inputMode="numeric"
        autoComplete="one-time-code"
        aria-invalid={errorId !== undefined}
        aria-describedby={errorId}
        value={value}
        onChange={change}
        onBeforeInput={(event) => {
          // Refused here, the selected box stays selected. `change` refuses what slips through.
          if (!/[\d\n]/.test(event.data ?? "")) {
            event.preventDefault();
          }
        }}
        onPaste={paste}
        onKeyDown={moveByKey}
        onClick={moveByPointer}
        onFocus={(event) => {
          showActiveBox(event.currentTarget);
        }}
        onBlur={() => {
          setActiveBox(undefined);
        }}
        className="absolute inset-0 size-full forced-color-adjust-none bg-transparent text-base text-transparent caret-transparent outline-none selection:bg-transparent selection:text-transparent"
      />
    </div>
  );
};
