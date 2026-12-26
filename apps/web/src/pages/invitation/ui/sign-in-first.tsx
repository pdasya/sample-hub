import { Link, useLocation } from "react-router";

import { PATHS } from "@shared/config";
import { returnState } from "@shared/lib/return-state";
import { Button } from "@shared/ui/button";

import { INVITATION_STRINGS } from "../config/strings";

const STRINGS = INVITATION_STRINGS.signedOut;

export const SignInFirst = ({ email }: { email: string }) => {
  const state = returnState(useLocation(), email);

  return (
    <>
      <p className="m-0 text-(--color-zinc-600)">{STRINGS.explanation}</p>
      <div className="flex flex-col gap-3">
        <Button asChild size="lg">
          <Link to={PATHS.signIn} state={state}>
            {STRINGS.signIn}
          </Link>
        </Button>
        <Button asChild size="lg" variant="outline">
          <Link to={PATHS.signUp} state={state}>
            {STRINGS.signUp}
          </Link>
        </Button>
      </div>
      <p className="m-0 text-center text-[13px] text-(--color-zinc-600)">
        {STRINGS.unknownSender}
      </p>
    </>
  );
};
