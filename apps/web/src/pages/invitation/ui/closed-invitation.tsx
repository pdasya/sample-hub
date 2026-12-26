import { useEffect, useRef } from "react";
import { Link } from "react-router";

import { PATHS } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";

import { INVITATION_STRINGS } from "../config/strings";

export const ClosedInvitation = ({
  texts: { title, explanation },
}: {
  texts: { title: string; explanation: string };
}) => {
  const link = useRef<HTMLAnchorElement>(null);

  // After an answer, the button that had the focus is gone.
  useEffect(() => {
    link.current?.focus();
  }, []);

  return (
    <>
      <PageHeading title={title} subtitle={explanation} />
      <Button asChild size="lg" variant="outline">
        <Link ref={link} to={PATHS.home}>
          {INVITATION_STRINGS.openApp}
        </Link>
      </Button>
    </>
  );
};
