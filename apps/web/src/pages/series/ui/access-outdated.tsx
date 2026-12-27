import { Button } from "@shared/ui/button";
import { FailureAlert } from "@shared/ui/failure-alert";

import { SERIES_STRINGS } from "../config/strings";

const STRINGS = SERIES_STRINGS.access.outdated;

/** The people that were loaded before stay on the screen, but may have another role by now. */
export const AccessOutdated = ({ onRetry }: { onRetry: () => void }) => (
  <FailureAlert
    texts={STRINGS}
    action={
      <Button variant="outline" size="sm" className="mt-2" onClick={onRetry}>
        {STRINGS.retry}
      </Button>
    }
  />
);
