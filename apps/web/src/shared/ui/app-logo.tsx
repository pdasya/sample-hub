import { cn } from "../lib/utils";

/** The mark without the name. Its colours can be swapped on a dark background. */
export const AppLogo = ({ className }: { className?: string }) => (
  <span
    className={cn(
      "flex size-8 flex-none items-center justify-center rounded-lg bg-primary text-primary-foreground",
      className,
    )}
  >
    <svg
      viewBox="0 0 24 24"
      fill="none"
      stroke="currentColor"
      strokeWidth="2"
      strokeLinecap="round"
      strokeLinejoin="round"
      aria-hidden="true"
      className="size-4.5"
    >
      <rect x="4" y="3" width="6" height="18" rx="1.5" />
      <rect x="14" y="3" width="6" height="18" rx="1.5" />
      <path d="M10 7h4" />
      <path d="M10 17h4" />
    </svg>
  </span>
);
