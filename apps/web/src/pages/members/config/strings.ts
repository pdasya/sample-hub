import type { Schema } from "@shared/api";
import { LANGUAGE, localized } from "@shared/config";

/** Keeps a name with characters that change the direction of writing from garbling the text. */
const isolated = (name: string) => `\u2068${name}\u2069`;

const longDate = (time: Date) =>
  new Intl.DateTimeFormat(LANGUAGE, { dateStyle: "long" }).format(time);

export const MEMBERS_STRINGS = localized({
  en: {
    title: "Members & access",
    subtitle:
      "Everyone listed here can open this space. People join only by invitation from an owner.",
    personal: {
      title: "Only you can open this space",
      explanation:
        "Nobody can be invited into a personal space. To work with others, open the menu with your spaces and create a new one.",
    },
    members: "Members",
    you: "You",
    roleOf: (name: string) => `Role of ${name}`,
    remove: "Remove",
    removeNamed: (name: string) => `Remove ${name}`,
    leave: "Leave space",
    cancel: "Cancel",
    confirm: {
      remove: {
        title: "Remove this person from the space?",
        explanation:
          "They lose access at once. Their account and everything they added stay, and invitations they sent stop working.",
        submit: "Remove",
        submitting: "Removing…",
      },
      leave: {
        title: "Leave this space?",
        explanation:
          "You lose access at once, and only an owner can invite you again. Everything you added stays, and invitations you sent stop working.",
        submit: "Leave space",
        submitting: "Leaving…",
      },
      ownRole: {
        title: "Give up your owner role?",
        explanation: (role: string) =>
          `Your role becomes ${role}, and you can no longer manage members. Only another owner can change this back. Invitations you sent stop working.`,
        submit: "Change my role",
        submitting: "Changing…",
      },
    },
    lastOwner: {
      title: "The space needs an owner",
      explanation:
        "Nothing was changed. Make someone else an owner first, then try again.",
    },
    done: {
      removed: "The person was removed and can no longer open this space.",
      ownRole: "Your role was changed.",
      invited: (email: string) => `The invitation for ${email} is on its way.`,
      withdrawn: (email: string) =>
        `The invitation for ${email} was withdrawn. Its link no longer works.`,
    },
    invitations: {
      title: "Open invitations",
      none: "Nobody is invited at the moment.",
      summary: (role: string, inviter: string) =>
        `${role}, invited by ${isolated(inviter)}`,
      summaryUntil: (role: string, inviter: string, end: Date) =>
        `${role}, invited by ${isolated(inviter)}, works until ${longDate(end)}`,
      expired: "Expired",
      notSent: "Email not sent yet",
      sendAgain: "Send again",
      sendAgainTo: (email: string) => `Send again to ${email}`,
      sendingAgain: "Sending…",
      withdraw: "Withdraw",
      withdrawFrom: (email: string) => `Withdraw the invitation for ${email}`,
      withdrawing: "Withdrawing…",
    },
    invite: {
      open: "Invite someone",
      title: "Invite to this space",
      explanation:
        "They get an email with a link that works for 7 days and only for this address.",
      email: "Email",
      role: "Role",
      submit: "Send invitation",
      submitting: "Sending…",
      close: "Close",
      alreadyMember: {
        title: "Already a member",
        explanation:
          "The person with this address can already open this space.",
      },
      tooMany: {
        title: "Too many invitations today",
        explanation:
          "You can send 50 within a day. Try again tomorrow, or ask another owner.",
      },
    },
    roles: "Roles",
    roleAccess: {
      owner:
        "Sees and changes everything, invites people and sets their roles.",
      editor: "Sees everything and can change it.",
      viewer: "Sees everything, but cannot change it.",
    } satisfies Record<Schema<"Role">, string>,
  },
});
