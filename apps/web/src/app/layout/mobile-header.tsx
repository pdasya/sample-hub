import { MenuIcon } from "lucide-react";
import { useRef, useState } from "react";

import { Button } from "@/shared/ui/button";
import {
  Sheet,
  SheetContent,
  SheetHeader,
  SheetTitle,
  SheetTrigger,
} from "@/shared/ui/sheet";

import { APP_STRINGS } from "../config/strings";
import { HomeLink } from "./home-link";
import { NavigationLinks } from "./navigation-links";

/** Replaces the sidebar on a narrow screen, where it would push the page out of sight. */
export const MobileHeader = ({ focusPage }: { focusPage: () => void }) => {
  const [isOpen, setIsOpen] = useState(false);
  const closedByLink = useRef(false);

  const closeAfterNavigation = () => {
    closedByLink.current = true;
    setIsOpen(false);
  };

  return (
    <header className="sticky top-0 z-40 flex items-center justify-between border-b bg-background px-4 py-2 lg:hidden print:hidden">
      <HomeLink />
      <Sheet open={isOpen} onOpenChange={setIsOpen}>
        <SheetTrigger asChild>
          <Button variant="outline">
            <MenuIcon aria-hidden="true" />
            {APP_STRINGS.menu}
          </Button>
        </SheetTrigger>
        <SheetContent
          closeLabel={APP_STRINGS.closeMenu}
          aria-describedby={undefined}
          onCloseAutoFocus={(event) => {
            if (closedByLink.current) {
              // By default the focus returns to the menu button.
              event.preventDefault();
              closedByLink.current = false;
              focusPage();
            }
          }}
        >
          <SheetHeader>
            <SheetTitle>{APP_STRINGS.menu}</SheetTitle>
          </SheetHeader>
          <div className="flex flex-col gap-5 px-3 pb-4">
            <NavigationLinks onNavigate={closeAfterNavigation} />
          </div>
        </SheetContent>
      </Sheet>
    </header>
  );
};
