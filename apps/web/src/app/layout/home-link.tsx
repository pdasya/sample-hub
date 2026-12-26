import { Link } from "react-router";

import { PATHS, SHARED_STRINGS, workspacePaths } from "@shared/config";
import { AppLogo } from "@shared/ui/app-logo";

import { useOpenWorkspace } from "./open-workspace";

/** The logo and the name. Leads to Home of the open workspace. */
export const HomeLink = () => {
  const openWorkspace = useOpenWorkspace();

  return (
    <Link
      to={
        openWorkspace === undefined
          ? PATHS.home
          : workspacePaths(openWorkspace.id).home
      }
      className="flex w-fit flex-none items-center gap-2.5 rounded-md px-1.5"
    >
      <AppLogo />
      <span className="text-[15px] font-semibold max-lg:sr-only">
        {SHARED_STRINGS.appName}
      </span>
    </Link>
  );
};
