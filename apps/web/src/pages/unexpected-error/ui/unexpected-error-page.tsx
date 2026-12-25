import { PageHeading } from "@/shared/ui/layout";
import { ErrorState } from "@/shared/ui/screen-states";

import { UNEXPECTED_ERROR_STRINGS } from "../config/strings";

/** Replaces a screen that failed while it was drawn. */
export const UnexpectedErrorPage = () => (
  <div className="flex flex-col gap-5">
    <PageHeading title={UNEXPECTED_ERROR_STRINGS.title} />
    <ErrorState />
  </div>
);
