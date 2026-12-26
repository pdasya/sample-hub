import { useCallback, useEffect, useRef } from "react";
import {
  NavigationType,
  Outlet,
  ScrollRestoration,
  useLocation,
  useNavigationType,
} from "react-router";

import { APP_STRINGS } from "../config/strings";
import { HomeLink } from "./home-link";
import { LeaveGuard } from "./leave-guard";
import { MobileHeader } from "./mobile-header";
import { NavigationLinks } from "./navigation-links";
import { SignedInPerson } from "./signed-in-person";
import { WorkspaceSwitcher } from "./workspace-switcher";

const CONTENT_ID = "content";

/** The frame of every screen: navigation on the left, the page on the right. */
export const AppLayout = () => {
  const { pathname } = useLocation();
  const navigationType = useNavigationType();
  const isFirstPage = useRef(navigationType === NavigationType.Pop);
  const content = useRef<HTMLElement>(null);
  const shownPath = useRef(pathname);

  const focusPage = useCallback(() => {
    content.current?.focus({ preventScroll: true });
  }, []);

  // After signing in this frame is new, and the field that had the focus is gone.
  useEffect(() => {
    if (!isFirstPage.current) {
      focusPage();
    }
  }, [focusPage]);

  // The browser does this for a page load, but not when the router swaps the page. Filters, kept in
  // the query, do not count as another page. A redirect belongs to the navigation before it.
  useEffect(() => {
    if (shownPath.current !== pathname) {
      shownPath.current = pathname;

      if (navigationType !== NavigationType.Replace) {
        focusPage();
      }
    }
  }, [pathname, navigationType, focusPage]);

  return (
    <div className="min-h-dvh bg-(--color-zinc-50) lg:flex">
      <a
        href={`#${CONTENT_ID}`}
        className="sr-only rounded-md bg-primary px-4 py-2 font-medium text-primary-foreground focus:not-sr-only focus:fixed focus:top-2 focus:left-2 focus:z-50"
      >
        {APP_STRINGS.skipToContent}
      </a>
      <MobileHeader focusPage={focusPage} />
      <div className="sticky top-0 hidden h-dvh w-58 flex-none flex-col gap-5 overflow-y-auto border-r bg-background px-3 py-4 lg:flex print:hidden">
        <HomeLink />
        <WorkspaceSwitcher focusPage={focusPage} />
        <NavigationLinks />
        <SignedInPerson />
      </div>
      <main
        ref={content}
        id={CONTENT_ID}
        tabIndex={-1}
        className="min-w-0 flex-1 px-4 pt-6 pb-10 outline-none lg:px-8"
      >
        <Outlet />
      </main>
      <LeaveGuard />
      <ScrollRestoration />
    </div>
  );
};
