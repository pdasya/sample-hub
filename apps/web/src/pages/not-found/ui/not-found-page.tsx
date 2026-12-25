import { Link } from "react-router";

import { PATHS, SHARED_STRINGS } from "@/shared/config";
import { Button } from "@/shared/ui/button";
import { PageHeading } from "@/shared/ui/layout";

import { NOT_FOUND_STRINGS } from "../config/strings";

export const NotFoundPage = () => (
  <div className="flex flex-col items-start gap-5">
    <PageHeading
      title={NOT_FOUND_STRINGS.title}
      subtitle={NOT_FOUND_STRINGS.explanation}
    />
    <Button asChild variant="outline">
      <Link to={PATHS.home}>{SHARED_STRINGS.goHome}</Link>
    </Button>
  </div>
);
