import type { Schema } from "@shared/api";

type Provider = Schema<"Provider">;
type StepOfApi =
  | Schema<"EnterAddressStep">
  | Schema<"EnterCodeStep">
  | Schema<"LinkAccountStep">;

/** What the person entered because the other service sent no address. */
export type EnteredAddress = Schema<"ExternalSignInAddress">;

/**
 * What is left to do after the other service has answered. `entered` is there once the person has
 * entered an address, so that it can be corrected.
 */
export type PendingStep = StepOfApi & {
  provider: Provider;
  entered?: EnteredAddress | undefined;
};

/**
 * Travels in the history entry, so that the page still asks for the code after a phone has reloaded
 * it while the person was reading the email.
 */
export const pendingState = (
  step: StepOfApi,
  provider: Provider,
  entered?: EnteredAddress,
) => ({
  pendingStep: { ...step, provider, entered } satisfies PendingStep,
});

/** Only this app writes history entries, so the step is not checked field by field. */
export const readPendingStep = (state: unknown) =>
  ((state ?? {}) as { pendingStep?: PendingStep }).pendingStep;
