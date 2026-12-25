import {
  CircleAlertIcon,
  InboxIcon,
  LoaderCircleIcon,
  LockIcon,
  type LucideIcon,
  WifiOffIcon,
} from "lucide-react";
import { type ReactNode, useEffect, useState } from "react";
import { Link } from "react-router";

import { ApiError, ApiErrorCode } from "../api";
import { PATHS, SHARED_STRINGS } from "../config";
import { cn } from "../lib/utils";
import { Button } from "./button";

const STRINGS = SHARED_STRINGS.states;

/** Room for a text of three lines and a button, so that a screen does not jump between states. */
const STATE_HEIGHT = "min-h-72";

/** The title is no heading, because a state stands on a screen as well as inside a panel. */
const StateFrame = ({
  icon: Icon,
  title,
  explanation,
  action,
  role,
  className,
  iconClassName,
}: {
  icon: LucideIcon;
  title: string;
  explanation?: string | undefined;
  action?: ReactNode;
  role?: "alert";
  className?: string;
  iconClassName?: string;
}) => (
  <div
    role={role}
    className={cn(
      STATE_HEIGHT,
      "flex flex-col items-center justify-center gap-2.5 rounded-xl border bg-card px-6 py-10 text-center text-card-foreground",
      className,
    )}
  >
    <span className="flex size-11 flex-none items-center justify-center rounded-lg bg-muted text-(--color-zinc-600)">
      <Icon aria-hidden="true" className={cn("size-5.5", iconClassName)} />
    </span>
    <p className="m-0 text-lg font-semibold">{title}</p>
    {explanation !== undefined && (
      <p className="m-0 max-w-130 text-balance text-(--color-zinc-600)">
        {explanation}
      </p>
    )}
    {action}
  </div>
);

const LOADING_DELAY_MS = 300;

/**
 * Appears after a moment, so that a fast answer does not make the screen flicker. The status
 * element is there from the start: screen readers announce text that is added to it, and often
 * miss an element that arrives with its text.
 */
export const LoadingState = () => {
  const [isSlow, setIsSlow] = useState(false);

  useEffect(() => {
    const timer = setTimeout(() => {
      setIsSlow(true);
    }, LOADING_DELAY_MS);

    return () => {
      clearTimeout(timer);
    };
  }, []);

  return (
    <div role="status" className={STATE_HEIGHT}>
      {isSlow && (
        <StateFrame
          icon={LoaderCircleIcon}
          title={STRINGS.loading}
          iconClassName="animate-spin motion-reduce:animate-none"
        />
      )}
    </div>
  );
};

/** Nothing to show, and nothing went wrong. The screen says what is missing and how to add it. */
export const EmptyState = ({
  icon = InboxIcon,
  title,
  explanation,
  action,
}: {
  icon?: LucideIcon;
  title: string;
  explanation?: string;
  action?: ReactNode;
}) => (
  <StateFrame
    icon={icon}
    title={title}
    explanation={explanation}
    action={action}
    className="border-dashed border-(--color-zinc-300)"
  />
);

const reloadPage = () => {
  window.location.reload();
};

const FailedState = ({
  icon,
  texts,
  onRetry = reloadPage,
}: {
  icon: LucideIcon;
  texts: { title: string; explanation: string };
  onRetry?: (() => void) | undefined;
}) => (
  <StateFrame
    role="alert"
    icon={icon}
    title={texts.title}
    explanation={texts.explanation}
    action={
      <Button
        variant="outline"
        onClick={() => {
          onRetry();
        }}
      >
        {STRINGS.error.retry}
      </Button>
    }
  />
);

/**
 * Takes no error and no text on purpose: a message of the server or of the browser can hold data.
 * Without `onRetry` it loads the whole page again.
 */
export const ErrorState = ({ onRetry }: { onRetry?: () => void }) => (
  <FailedState icon={CircleAlertIcon} texts={STRINGS.error} onRetry={onRetry} />
);

/**
 * For the API's 404: it does not tell a hidden record from a missing one, so the text must not say
 * that the record exists. A 403 is a refused change of a visible record: the screen stays and shows
 * `ChangeFailedAlert` next to the action.
 */
export const NoAccessState = () => (
  <StateFrame
    icon={LockIcon}
    title={STRINGS.noAccess.title}
    explanation={STRINGS.noAccess.explanation}
    action={
      <Button asChild variant="outline">
        <Link to={PATHS.home}>{SHARED_STRINGS.goHome}</Link>
      </Button>
    }
  />
);

/**
 * For a query with `isLoadingError`. With `isError` alone, a failed refresh would replace data that
 * is already shown. The error only chooses the state, its text is not shown.
 */
export const LoadFailedState = ({
  error,
  onRetry,
}: {
  error: Error;
  onRetry: () => void;
}) => {
  const code = error instanceof ApiError ? error.code : undefined;

  if (code === ApiErrorCode.NotFound) {
    return <NoAccessState />;
  }

  if (code === ApiErrorCode.NetworkError) {
    return (
      <FailedState
        icon={WifiOffIcon}
        texts={STRINGS.lostConnection}
        onRetry={onRetry}
      />
    );
  }

  return <ErrorState onRetry={onRetry} />;
};
