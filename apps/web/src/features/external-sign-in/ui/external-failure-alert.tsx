import { FailureAlert } from "@shared/ui/failure-alert";

import { EXTERNAL_SIGN_IN_STRINGS } from "../config/strings";
import { ExternalFailure } from "../model/external-failure";

export const ExternalFailureAlert = ({
  failure,
}: {
  failure: ExternalFailure;
}) => (
  <FailureAlert
    variant={failure === ExternalFailure.Cancelled ? "default" : "destructive"}
    texts={EXTERNAL_SIGN_IN_STRINGS.failed[failure]}
  />
);
