import { localized, SHARED_STRINGS } from "@shared/config";

export const EXTERNAL_STEP_STRINGS = localized({
  en: {
    address: {
      title: "Add your email",
      explanation: (provider: string) =>
        `${provider} does not share your email. Enter it once, and we send a code to it.`,
      submit: "Send the code",
      submitting: "Sending the code…",
    },
    confirm: {
      title: "Confirm your email",
      explanation: (provider: string) =>
        `It works for 15 minutes. You need it only the first time you sign in with ${provider}.`,
    },
    link: {
      title: "You already have an account",
      explanation: (provider: string) =>
        `Enter the password of your Sample Hub account once. After that, ${provider} signs you in to it too.`,
      email: "Email",
      password: "Password",
      passwordMissing: "Enter your password",
      forgotPassword: "Forgot password?",
      submit: (provider: string) => `Sign in and connect ${provider}`,
      submitting: "Signing in…",
      otherWay: "Sign in another way",
    },
    noPassword: {
      title: "You already have an account",
      explanation: (email: string) =>
        `The account of ${email} has no password. Sign in the way you did when you created it.`,
      action: "Back to sign in",
    },
    failed: {
      ended: {
        title: "This sign-in can't be continued",
        explanation:
          "It was already used in another tab or is more than a day old. Start again.",
        action: "Back to sign in",
      },
      wrongPassword: {
        title: "Wrong password",
        explanation: "Check it and try again.",
      },
      tooManyAttempts: {
        title: "Too many attempts",
        explanation:
          "Signing in with this email is blocked for up to 15 minutes, also with the right password. Try again later.",
      },
      other: {
        title: "This did not work",
        explanation: SHARED_STRINGS.tryAgainOrTell,
      },
    },
  },
});
