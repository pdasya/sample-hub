import type { Ref } from "react";
import { Link } from "react-router";

import { PATHS } from "@shared/config";
import { Button } from "@shared/ui/button";
import { PageHeading } from "@shared/ui/layout";

import { INVITATION_STRINGS } from "../config/strings";

export const ClosedInvitation = ({
  titleRef,
  texts: { title, explanation },
}: {
  titleRef?: Ref<HTMLHeadingElement> | undefined;
  texts: { title: string; explanation: string };
}) => (
  <>
    <PageHeading titleRef={titleRef} title={title} subtitle={explanation} />
    <Button asChild size="lg" variant="outline">
      <Link to={PATHS.home}>{INVITATION_STRINGS.openApp}</Link>
    </Button>
  </>
);
