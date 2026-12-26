import type { Schema } from "@shared/api";
import { LANGUAGE, localized, SHARED_STRINGS } from "@shared/config";

interface Texts {
  title: string;
  explanation: string;
}

type EndedState = Exclude<Schema<"InvitationView">["state"], "open">;

const askForNew = "Ask the person who invited you for a new one.";

export const INVITATION_STRINGS = localized({
  en: {
    title: "Accept the invitation",
    invitedYou: (name: string) => `${name} invited you`,
    to: "to",
    as: "as",
    roleAccess: {
      owner: "You will be able to change everything in it and manage members.",
      editor: "You will see everything in it and can change it.",
      viewer: "You will see everything in it, but cannot change it.",
    } satisfies Record<Schema<"Role">, string>,
    invitationFor: "Invitation for",
    worksUntil: (time: Date) =>
      `works until ${new Intl.DateTimeFormat(LANGUAGE, { dateStyle: "long" }).format(time)}`,
    signedOut: {
      explanation:
        "The invitation is tied to this address. Sign in or create an account with it, and you come back here.",
      signIn: "Sign in",
      signUp: "Create an account",
      unknownSender: "If you do not know this person, close this page.",
    },
    signedInAs: "You are signed in as",
    answers: {
      accept: {
        action: "Accept and open the space",
        sending: "Opening the space…",
      },
      decline: { action: "Decline invitation", sending: "Declining…" },
    } satisfies Record<Schema<"Answer">, { action: string; sending: string }>,
    otherAccount: {
      title: "This invitation is for another address",
      explanation: (invited: string, current: string) =>
        `It is for ${invited}, and you are signed in as ${current}. Sign out, then sign in or create an account with the invited address.`,
      signOut: "Sign out",
      signingOut: "Signing out…",
    },
    ended: {
      expired: {
        title: "This invitation has expired",
        explanation: `It worked for 7 days. ${askForNew}`,
      },
      accepted: {
        title: "This invitation was already accepted",
        explanation:
          "The space is open to the account that accepted it. You find it in Sample Hub, in the list of your spaces.",
      },
      declined: {
        title: "This invitation was declined",
        explanation:
          "If you changed your mind, ask the person who invited you for a new one.",
      },
      revoked: {
        title: "This invitation was withdrawn",
        explanation: `An owner of the space ended it. ${askForNew}`,
      },
      replaced: {
        title: "There is a newer invitation",
        explanation:
          "It was sent to the same address. Use the link in the latest email.",
      },
    } satisfies Record<EndedState, Texts>,
    brokenLink: {
      title: "This link does not work",
      explanation:
        "It may have been cut off. Open it from the email again, or copy all of it.",
    },
    openApp: `Open ${SHARED_STRINGS.appName}`,
    failed: {
      title: "This did not work",
      explanation: SHARED_STRINGS.tryAgainOrTell,
    },
  },
});
