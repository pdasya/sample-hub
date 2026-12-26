import type { Schema } from "@shared/api";
import { localized, SHARED_STRINGS } from "@shared/config";

/** Their own names, the same in every language. */
export const PROVIDER_NAMES: Record<Schema<"Provider">, string> = {
  google: "Google",
  orcid: "ORCID",
};

export const PROVIDERS = Object.keys(PROVIDER_NAMES) as Schema<"Provider">[];

export const EXTERNAL_SIGN_IN_STRINGS = localized({
  en: {
    continueWith: (name: string) => `Continue with ${name}`,
    opening: (name: string) => `Opening ${name}…`,
    orWithEmail: "or with email",
    failed: {
      cancelled: {
        title: "Signing in was cancelled",
        explanation:
          "Nothing was created or changed. Try again, or use your email.",
      },
      ended: {
        title: "This sign-in can't be continued",
        explanation:
          "It was already used, is too old, or was started in another browser. Start again here.",
      },
      tooManyEmails: SHARED_STRINGS.tooManyEmails,
      lostConnection: SHARED_STRINGS.states.lostConnection,
      other: {
        title: "Signing in did not work",
        explanation: SHARED_STRINGS.tryAgainOrTell,
      },
    },
  },
});
