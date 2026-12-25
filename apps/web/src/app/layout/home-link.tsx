import { Link } from "react-router";

import { PATHS, SHARED_STRINGS } from "@/shared/config";
import { AppLogo } from "@/shared/ui/app-logo";

/** The logo and the name. */
export const HomeLink = () => (
  <Link
    to={PATHS.home}
    className="flex items-center gap-2.5 w-fit rounded-md px-1.5"
  >
    <AppLogo />
    <span className="text-[15px] font-semibold">{SHARED_STRINGS.appName}</span>
  </Link>
);
