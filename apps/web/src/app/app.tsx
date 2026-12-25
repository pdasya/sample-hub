import { SHARED_STRINGS } from "@/shared/config";
import { PageHeading } from "@/shared/ui/layout";

export const App = () => (
  <main className="mx-auto max-w-(--layout-max-width) p-6">
    <PageHeading title={SHARED_STRINGS.appName} />
  </main>
);
