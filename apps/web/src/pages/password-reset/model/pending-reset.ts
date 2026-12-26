/** A reset that waits for its code. */
export interface PendingReset {
  id: string;
  email: string;
}

/**
 * Travels in the history entry, so that the page still asks for the code after a phone has reloaded
 * it while the person was reading the email.
 */
export const pendingState = ({ id, email }: PendingReset) => ({
  pendingReset: { id, email },
});

export const readPendingReset = (state: unknown): PendingReset | undefined => {
  const { pendingReset } = (state ?? {}) as {
    pendingReset?: Partial<PendingReset>;
  };

  return typeof pendingReset?.id === "string" &&
    typeof pendingReset.email === "string"
    ? { id: pendingReset.id, email: pendingReset.email }
    : undefined;
};
