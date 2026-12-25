import { Link } from "react-router";

import { PATHS, SHARED_STRINGS } from "@/shared/config";

/** The logo and the name. */
export const HomeLink = () => (
  <Link
    to={PATHS.home}
    className="flex items-center gap-2.5 w-fit rounded-md px-1.5"
  >
    <span className="flex size-8 flex-none items-center justify-center rounded-lg bg-primary text-primary-foreground">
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
    <span className="text-[15px] font-semibold">{SHARED_STRINGS.appName}</span>
  </Link>
);
