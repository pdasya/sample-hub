import { localized } from "@/shared/config";

export const SIGN_IN_STRINGS = localized({
  en: {
    title: "Sign in",
    welcome: "Welcome back.",
    email: "Email",
    emailPlaceholder: "name@university.edu",
    emailInvalid: "Enter an email like name@university.edu",
    password: "Password",
    passwordMissing: "Enter your password",
    submit: "Sign in",
    submitting: "Signing in…",
    noAccount: "No account yet? You can join only by invitation.",
    about: {
      label: "About",
      slogan: "Every sample, every step, in one place.",
      explanation:
        "Track series from weighing to measurement, plot data as it arrives and share it with your group.",
      points: [
        "Shared and personal spaces",
        "Who changed what, and when",
        "Seeband fits only when you need them",
      ],
    },
    failed: {
      wrongCredentials: {
        title: "Wrong email or password",
        explanation: "Check both and try again.",
      },
      tooManyAttempts: {
        title: "Too many attempts",
        explanation:
          "Signing in with this email is blocked for up to 15 minutes, also with the right password. Try again later.",
      },
      lostConnection: {
        title: "No connection to Sample Hub",
        explanation: "Check your internet connection, then try again.",
      },
      other: {
        title: "Signing in did not work",
        explanation:
          "Try again. If it keeps happening, tell the person who runs Sample Hub.",
      },
    },
  },
});
