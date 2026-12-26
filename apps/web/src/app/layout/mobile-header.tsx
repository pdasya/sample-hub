import { MenuIcon } from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useLocation } from "react-router";

import { Button } from "@shared/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@shared/ui/sheet";

import { APP_STRINGS } from "../config/strings";
import { HomeLink } from "./home-link";
import { NavigationLinks } from "./navigation-links";
import { SignedInPerson } from "./signed-in-person";
import { WorkspaceSwitcher } from "./workspace-switcher";

/** The width at which the `lg:` classes show the sidebar. */
const WIDE_LAYOUT = "(min-width: 64rem)";

/** Replaces the sidebar on a narrow screen, where it would push the page out of sight. */
export const MobileHeader = ({ focusPage }: { focusPage: () => void }) => {
  const [isOpen, setIsOpen] = useState(false);
  const closedByPerson = useRef(false);

  // Closes the menu on every navigation: a link of the menu, the browser's Back, a redirect.
  const { key } = useLocation();
  const [shownKey, setShownKey] = useState(key);

  if (key !== shownKey) {
    setShownKey(key);
    setIsOpen(false);
  }

  // The menu is drawn in the body, so hiding the header does not hide it.
  useEffect(() => {
    const wideLayout = window.matchMedia(WIDE_LAYOUT);
    const close = () => {
      setIsOpen(false);
    };
    wideLayout.addEventListener("change", close);

    return () => {
      wideLayout.removeEventListener("change", close);
    };
  }, []);

  const changeOpen = (open: boolean) => {
    closedByPerson.current = !open;
    setIsOpen(open);
  };

  return (
    <header className="sticky top-0 z-40 flex items-center justify-between gap-2 border-b bg-background px-4 py-2 lg:hidden print:hidden">
      <HomeLink />
      <WorkspaceSwitcher focusPage={focusPage} />
      <Sheet open={isOpen} onOpenChange={changeOpen}>
        <SheetTrigger asChild>
          <Button variant="outline">
            <MenuIcon aria-hidden="true" />
            {APP_STRINGS.menu}
          </Button>
        </SheetTrigger>
        <SheetContent
          closeLabel={APP_STRINGS.closeMenu}
          aria-describedby={undefined}
          onOpenAutoFocus={(event) => {
            // By default the focus skips the links and lands on the button for signing out.
            event.preventDefault();
            (event.currentTarget as HTMLElement).focus();
          }}
          onCloseAutoFocus={(event) => {
            // By default the focus returns to the menu button.
            if (!closedByPerson.current) {
              event.preventDefault();
              focusPage();
            }
          }}
        >
          <SheetHeader>
            <SheetTitle>{APP_STRINGS.menu}</SheetTitle>
          </SheetHeader>
          <div className="flex flex-col gap-5 px-3 pb-4">
            <NavigationLinks />
            <SignedInPerson />
          </div>
        </SheetContent>
      </Sheet>
    </header>
  );
};
