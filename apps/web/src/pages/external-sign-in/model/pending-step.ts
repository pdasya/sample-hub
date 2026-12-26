import type { Schema } from "@shared/api";

type Provider = Schema<"Provider">;
type StepOfApi = Schema<"EnterCodeStep"> | Schema<"LinkAccountStep">;

/** What is left to do after the other service has answered. */
export type PendingStep = StepOfApi & { provider: Provider };

/**
 * Travels in the history entry, so that the page still asks for the code after a phone has reloaded
 * it while the person was reading the email.
 */
export const pendingState = (step: StepOfApi, provider: Provider) => ({
  pendingStep: { ...step, provider },
});

/** Only this app writes history entries, so the step is not checked field by field. */
export const readPendingStep = (state: unknown) =>
  ((state ?? {}) as { pendingStep?: PendingStep }).pendingStep;
