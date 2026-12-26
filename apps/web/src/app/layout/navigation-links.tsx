import { type ReactNode, useId } from "react";
import { NavLink } from "react-router";

import { workspacePaths } from "@shared/config";
import { cn } from "@shared/lib/utils";
import { Badge } from "@shared/ui/badge";

import { APP_STRINGS } from "../config/strings";
import { MODULE_LINKS, SCREEN_LINKS } from "./navigation";
import { useOpenWorkspace } from "./open-workspace";

const LinkGroup = ({
  title,
  children,
}: {
  title: string;
  children: ReactNode;
}) => {
  const titleId = useId();

  return (
    <nav aria-labelledby={titleId} className="flex flex-col gap-0.5">
      <span
        id={titleId}
        className="px-2 pb-1 text-[11px] font-semibold tracking-wider text-(--color-zinc-600) uppercase"
      >
        {title}
      </span>
      <ul className="m-0 flex list-none flex-col gap-0.5 p-0">{children}</ul>
    </nav>
  );
};

const NavigationLink = ({
  to,
  end = false,
  children,
}: {
  to: string;
  end?: boolean;
  children: ReactNode;
}) => (
  <li>
    <NavLink
      to={to}
      end={end}
      className={({ isActive }) =>
        cn(
          "flex h-11 items-center gap-2.5 rounded-md px-2 font-medium lg:h-8.5",
          isActive
            ? "bg-accent text-accent-foreground"
            : "text-(--color-zinc-700) hover:bg-accent/60 hover:text-accent-foreground",
        )
      }
    >
      {children}
    </NavLink>
  </li>
);

export const NavigationLinks = () => {
  const openWorkspace = useOpenWorkspace();

  if (openWorkspace === undefined) {
    return null;
  }
  const paths = workspacePaths(openWorkspace.id);

  return (
    <>
      <LinkGroup title={APP_STRINGS.inThisSpace}>
        {SCREEN_LINKS.map(({ id, icon: Icon }) => (
          <NavigationLink key={id} to={paths[id]} end={id === "home"}>
            <Icon aria-hidden="true" className="size-4 flex-none" />
            {APP_STRINGS.screens[id]}
          </NavigationLink>
        ))}
      </LinkGroup>
      <LinkGroup title={APP_STRINGS.modules}>
        {MODULE_LINKS.map(({ id, icon, colorClass }) => (
          <NavigationLink key={id} to={`${paths.modules}/${id}`}>
            <span
              className={cn(
                "flex size-6 flex-none items-center justify-center rounded-md bg-[color-mix(in_srgb,currentColor_7%,var(--background))]",
                colorClass,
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
                className="size-3.5"
              >
                <path d={icon} />
              </svg>
            </span>
            <span className="min-w-0 flex-1 truncate">
              {APP_STRINGS.moduleNames[id]}
            </span>
            <Badge
              variant="secondary"
              className="border-border py-0 text-[11px] text-(--color-zinc-700)"
            >
              {APP_STRINGS.planned}
            </Badge>
          </NavigationLink>
        ))}
      </LinkGroup>
    </>
  );
};
