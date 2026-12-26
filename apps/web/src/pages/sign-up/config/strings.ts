import { localized, SHARED_STRINGS } from "@shared/config";

export const SIGN_UP_STRINGS = localized({
  en: {
    title: "Create your account",
    name: "Full name",
    namePlaceholder: "As colleagues should see it",
    nameMissing: "Enter your name",
    nameInvalid: "Use at most 200 characters, all in one line",
    email: "Work email",
    password: "Password",
    submit: "Create account",
    submitting: "Sending the code…",
    haveAccount: "Already have an account?",
    signIn: "Sign in",
    confirm: {
      title: "Confirm your email",
      explanation:
        "It works for 15 minutes. Your account is created when you enter it.",
    },
    failed: {
      signUpGone: {
        title: "This sign-up is closed",
        explanation:
          "It was already confirmed or is more than a day old. Sign in, or fill in the form again.",
        action: "Fill in the form again",
      },
      other: {
        title: "This did not work",
        explanation: SHARED_STRINGS.tryAgainOrTell,
      },
    },
  },
});
