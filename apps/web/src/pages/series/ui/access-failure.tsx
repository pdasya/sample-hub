import { useEffect, useRef } from "react";

import { ChangeFailedAlert } from "@shared/ui/change-failed-alert";

/**
 * Takes the focus, because the row that it is about can be out of sight or gone. `onReload` gets the
 * element that had the focus before.
 */
export const AccessFailure = ({
  about,
  error,
  onReload,
}: {
  /** The person or the group that the change was about. */
  about: string;
  error: Error;
  onReload: (focusedBefore: Element | null) => void;
}) => {
  const element = useRef<HTMLDivElement>(null);
  const focusedBefore = useRef<Element>(null);

  useEffect(() => {
    if (!element.current?.contains(document.activeElement)) {
      focusedBefore.current = document.activeElement;
    }
    element.current?.focus();
  }, [error]);

  return (
    <div
      ref={element}
      role="group"
      aria-label={about}
      tabIndex={-1}
      className="flex flex-col gap-1.5 outline-none"
    >
      <p className="m-0 font-medium wrap-anywhere">
        <bdi>{about}</bdi>
      </p>
      <ChangeFailedAlert
        error={error}
        onReload={() => {
          onReload(focusedBefore.current);
        }}
      />
    </div>
  );
};
