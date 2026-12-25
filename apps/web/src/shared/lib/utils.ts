import { type ClassValue, clsx } from "clsx";
import { extendTailwindMerge } from "tailwind-merge";

// Tokens of `@seeband/ui` whose names Tailwind does not have by itself.
const twMerge = extendTailwindMerge({
  extend: { theme: { shadow: ["card"] } },
});

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));
