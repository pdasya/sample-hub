/** A sign-up that waits for its code. */
export interface PendingSignUp {
  id: string;
  email: string;
}

/**
 * Travels in the history entry, so that the page still asks for the code after a phone has reloaded
 * it while the person was reading the email. Never put the password here: the browser saves it.
 */
export const pendingState = ({ id, email }: PendingSignUp) => ({
  pendingSignUp: { id, email },
});

export const readPendingSignUp = (
  state: unknown,
): PendingSignUp | undefined => {
  const { pendingSignUp } = (state ?? {}) as {
    pendingSignUp?: Partial<PendingSignUp>;
  };

  return typeof pendingSignUp?.id === "string" &&
    typeof pendingSignUp.email === "string"
    ? { id: pendingSignUp.id, email: pendingSignUp.email }
    : undefined;
};
