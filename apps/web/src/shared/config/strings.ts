import { localized } from "./language";

/** Text that several slices show. */
export const SHARED_STRINGS = localized({
  en: {
    appName: "Sample Hub",
    goHome: "Go to Home",
    roles: { owner: "Owner", editor: "Editor", viewer: "Viewer" },
    emailPlaceholder: "name@university.edu",
    emailInvalid: "Enter an email like name@university.edu",
    tryAgainOrTell:
      "Try again. If it keeps happening, tell the person who runs Sample Hub.",
    tooManyEmails: {
      title: "Too many emails to this address",
      explanation:
        "We send at most 5 within an hour. Try again later, up to an hour from now.",
    },
    person: {
      name: "Full name",
      namePlaceholder: "As colleagues should see it",
      nameMissing: "Enter your name",
      nameInvalid: "Use at most 200 characters, all in one line",
      email: "Work email",
    },
    showPassword: "Show password",
    hidePassword: "Hide password",
    newPassword: {
      tooShort: (length: number) =>
        `Use at least 15 characters. Now it has ${String(length)}.`,
      tooEasy:
        "This password is too easy to guess: it is your email address, one part repeated or a sequence.",
      tooLong: "Use at most 1024 characters.",
      invalid: "This password cannot be used. Choose another one.",
      confirm: "Confirm password",
      confirmMissing: "Enter the password again.",
      confirmDifferent: "The passwords don't match.",
    },
    emailCode: {
      label: "Code from the email",
      sentTo: "We sent a 6-digit code to",
      submit: "Confirm and open Sample Hub",
      submitting: "Confirming…",
      newCodeSent: "We sent a new code. The old one no longer works.",
      incomplete: "Enter all 6 digits.",
      wrong: "This code is wrong. Check the email and try again.",
      expired: "This code no longer works. Send a new one.",
      sendNew: "Send a new code",
      sendingNew: "Sending a new code…",
      noEmail: "No email? Check the spam folder, or",
      changeEmail: "use a different email",
    },
    states: {
      loading: "Loading…",
      error: {
        title: "This could not be shown",
        explanation:
          "Try again. If it keeps happening, tell the person who runs Sample Hub what you were doing.",
        retry: "Try again",
      },
      lostConnection: {
        title: "No connection to Sample Hub",
        explanation: "Check your internet connection, then try again.",
      },
      noAccess: {
        title: "You cannot open this",
        explanation:
          "It does not exist, or you have no access to it. If someone sent you the link, ask them to check the link and your access.",
      },
    },
    failedChange: {
      notSignedIn: {
        title: "You are signed out",
        explanation:
          "Your change was not saved. Sign in in a new tab, then come back and make it again.",
        signIn: "Sign in in a new tab",
      },
      forbidden: {
        title: "You cannot change this",
        explanation:
          "Nothing was changed. You have access to see it, but not to edit it.",
      },
      editConflict: {
        title: "Someone else changed this in the meantime",
        explanation:
          "Your change was not saved, so that theirs is not lost. Load the current version, then make your change again.",
        reload: "Load current version",
      },
      notFound: {
        title: "This is no longer available",
        explanation:
          "Your change was not saved. It was deleted, or you no longer have access to it.",
      },
      invalid: {
        title: "Some values cannot be saved",
        explanation: "Your change was not saved. Check what you entered.",
      },
      lostConnection: {
        title: "The connection was lost",
        explanation:
          "Your change may or may not have been saved. When you are online again, check before you repeat it.",
      },
      other: {
        title: "Something went wrong",
        explanation:
          "Your change may not have been saved. Check before you repeat it.",
      },
    },
  },
});
