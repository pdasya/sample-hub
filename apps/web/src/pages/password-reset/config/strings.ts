import { localized, SHARED_STRINGS } from "@shared/config";

export const PASSWORD_RESET_STRINGS = localized({
  en: {
    title: "Reset password",
    explanation:
      "We'll email you a 6-digit code. An account created with Google or ORCID has no password to reset.",
    email: "Email",
    submit: "Send code",
    submitting: "Sending the code…",
    backToSignIn: "Back to sign in",
    change: {
      title: "Set a new password",
      sentTo: {
        before: "If",
        after:
          "has an account, we sent it an email. If the account has a password, the email brings a 6-digit code, which works for 15 minutes.",
      },
      password: "New password",
      submit: "Save and sign in",
      submitting: "Saving…",
      newCodeSent:
        "If there is such an account, we sent it a new code. Use the newest one.",
    },
    failed: {
      lostConnection: {
        title: "The connection was lost",
        explanation:
          "Your password may already be changed. When you are online again, try to sign in with the new one first.",
      },
      tooManyCodes: {
        title: "Too many wrong codes",
        explanation:
          "To protect the account, no code works for this email for up to a day. Try again later. You can still sign in with your current password.",
        action: "Use a different email",
      },
      other: {
        title: "This did not work",
        explanation: SHARED_STRINGS.tryAgainOrTell,
      },
    },
  },
});
