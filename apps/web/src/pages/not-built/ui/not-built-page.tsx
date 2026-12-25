import { PageHeading } from "@/shared/ui/layout";

import { NOT_BUILT_STRINGS } from "../config/strings";

/** Holds the address of a screen until its own page replaces it in the routes. */
export const NotBuiltPage = ({ title }: { title: string }) => (
  <PageHeading title={title} subtitle={NOT_BUILT_STRINGS.explanation} />
);
